"""Publish profile cards from the repository root.

1. Edit assets/<name>-dark.svg. Run 'python scripts/cards.py render' with
   Playwright, Chromium and pngquant installed. Review and commit the SVGs and PNGs.
2. For a new card, add an img with src="./assets/<name>-dark.png" to README.md.
3. Run 'python scripts/cards.py pin' with Pillow installed. Commit the README
   and push both commits together. Keep the referenced commit in main's history.
"""

import argparse
import base64
import re
import subprocess
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

README = Path("README.md")
RAW = "https://raw.githubusercontent.com/Oskii/Oskii/"
WIDTH, HEIGHT, SCALE = 440, 124, 3


def render():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT},
                                device_scale_factor=SCALE, offline=True)
        for svg in sorted(Path("assets").glob("*-dark.svg")):
            data = base64.b64encode(svg.read_bytes()).decode()
            page.set_content(f'<body style="margin:0"><img src="data:image/svg+xml;base64,{data}">')
            page.evaluate("document.images[0].decode()")
            png = subprocess.check_output(
                ["pngquant", "--strip", "--nofs", "--speed=2", "96", "-"],
                input=page.screenshot(omit_background=True),
            )
            svg.with_suffix(".png").write_bytes(png)
        browser.close()


class Cards(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        if tag == "img":
            image = dict(attrs)
            if not image.get("alt", "").strip():
                raise ValueError(f"Missing card description: {image}")
            self.urls.append(image["src"])


def check(markdown):
    from PIL import Image

    cards = Cards()
    cards.feed(markdown)
    expected = [svg.with_suffix(".png") for svg in Path("assets").glob("*-dark.svg")]
    found = []
    for url in cards.urls:
        match = re.fullmatch(re.escape(RAW) + r"([a-f0-9]{40})/(assets/[a-z0-9-]+-dark\.png)", url)
        if not match:
            raise ValueError(f"Expected a direct PNG URL pinned to a commit: {url}")
        commit, path = match.groups()
        png = Path(path)
        # Compare with the exact bytes GitHub serves, even when main advances.
        for file in (png, png.with_suffix(".svg")):
            pinned = subprocess.check_output(["git", "show", f"{commit}:{file}"])
            if file.read_bytes() != pinned:
                raise ValueError(f"{file} differs from its pinned revision. Render and pin again.")
        with Image.open(png, formats=["PNG"]) as image:
            image.load()
            if image.size != (WIDTH * SCALE, HEIGHT * SCALE) or not image.convert("RGBA").getbbox():
                raise ValueError(f"Empty or incorrectly sized card: {png}")
        found.append(png)
    if not expected or Counter(found) != Counter(expected):
        raise ValueError("Each card must appear exactly once. Check the README and assets directory.")
    print(f"Verified {len(found)} profile cards.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["render", "check", "pin"])
    command = parser.parse_args().command
    if command == "render":
        render()
    else:
        text = README.read_text(encoding="utf-8")
        if command == "pin":
            revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
            text = re.sub(r'src="(?:\./|' + re.escape(RAW) + r'[a-f0-9]{40}/)(assets/[a-z0-9-]+-dark)\.(?:png|svg)"',
                          rf'src="{RAW}{revision}/\1.png"', text)
        check(text)
        if command == "pin":
            README.write_text(text, encoding="utf-8")
