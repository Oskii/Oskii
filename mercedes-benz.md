<p align="center">
  <a href="https://hackerbane.com/case-studies/mercedes-benz-odxtools">
    <img src="https://raw.githubusercontent.com/Oskii/Oskii/1dc76a39c4f16d6a6aca7d3104f9bbfde700129d/assets/mercedes-benz/hero.png" width="100%" alt="Mercedes-Benz odxtools: 3 merged fixes (#550, #558, #585) with full case study on hackerbane.com">
  </a>
</p>

<p align="center">
  <a href="https://github.com/Oskii">Back to profile</a> ·
  <a href="https://hackerbane.com/case-studies/mercedes-benz-odxtools">Full Hackerbane case study</a> ·
  <a href="https://github.com/mercedes-benz/odxtools/pulls?q=is%3Apr+author%3AOskii+is%3Amerged">All merged PRs on GitHub</a>
</p>

## Overview

Three merged security and reliability fixes contributed independently to **[mercedes-benz/odxtools](https://github.com/mercedes-benz/odxtools)**, Mercedes-Benz's open-source Python toolkit for ISO 22901 (ODX / PDX) automotive diagnostics.

| Pull Request | Area | Merged | Commit | Case Study |
| :--- | :--- | :--- | :--- | :--- |
| [#558](https://github.com/mercedes-benz/odxtools/pull/558) | ISO-TP reassembly state &amp; frame length validation | 2026-12-15 | [`afb768c`](https://github.com/mercedes-benz/odxtools/commit/afb768ca0566eb00955e52dc5a116cd7ee5ad95d) | [Read on hackerbane.com](https://hackerbane.com/case-studies/mercedes-benz-odxtools#pr-558) |
| [#550](https://github.com/mercedes-benz/odxtools/pull/550) | Cross-platform PDX auxiliary paths &amp; short-name regex | 2026-12-21 | [`e881c82`](https://github.com/mercedes-benz/odxtools/commit/e881c82ca5cdc77b9b1186651e4b1204dd98c6bc) | [Read on hackerbane.com](https://hackerbane.com/case-studies/mercedes-benz-odxtools#pr-550) |
| [#585](https://github.com/mercedes-benz/odxtools/pull/585) | Duplicate PDX archive member &amp; catalog collision rejection | 2026-12-21 | [`8abff03`](https://github.com/mercedes-benz/odxtools/commit/8abff038a3edbf8b955974a723c2706e74ef5dca) | [Read on hackerbane.com](https://hackerbane.com/case-studies/mercedes-benz-odxtools#pr-585) |

---

## 1. ISO-TP Reassembly State Reset and Frame Validation (PR #558)

<p align="center">
  <a href="https://hackerbane.com/case-studies/mercedes-benz-odxtools#pr-558">
    <img src="https://raw.githubusercontent.com/Oskii/Oskii/1dc76a39c4f16d6a6aca7d3104f9bbfde700129d/assets/mercedes-benz/pr-558-isotp.png" width="100%" alt="PR #558 visual diagram: ISO-TP reassembly state reset and frame validation before vs after fix. Click to read the Hackerbane case study.">
  </a>
</p>

### What went wrong
`odxtools snoop` decodes live CAN bus traffic and recorded diagnostic captures by reassembling multi-frame ISO-TP transfers back into complete diagnostic messages. Two bugs sat inside the ISO-TP state machine:

1. **Stale buffer replay:** After delivering a completed message, the decoder retained the reassembled payload and state counters instead of clearing them. A subsequent stray frame could cause the decoder to emit the previously delivered diagnostic response a second time, making a single vehicle response appear as a duplicate log entry.
2. **Unchecked frame lengths:** Empty or truncated CAN frames were indexed without validating payload length first, crashing decoding on malformed captures even with no vehicle connected.

### How it was fixed
- Cleared the reassembly buffer and reset transfer counters whenever a message completes or an interrupted transfer is abandoned, preventing stale payload replay or cross-message fragment mixing.
- Validated frame lengths before reading header or payload bytes so empty or truncated frames raise a clean protocol error and allow processing to continue safely.
- Added regression tests in [`tests/test_isotp_state_machine.py`](https://github.com/mercedes-benz/odxtools/blob/afb768ca0566eb00955e52dc5a116cd7ee5ad95d/tests/test_isotp_state_machine.py#L130-L152) that advance one frame past the first valid delivery to assert the buffer is cleared and no duplicate message is emitted (46 failing cases before the patch; all 327 tests passing after).

**Links:** [Merged PR #558](https://github.com/mercedes-benz/odxtools/pull/558) · [Commit `afb768c`](https://github.com/mercedes-benz/odxtools/commit/afb768ca0566eb00955e52dc5a116cd7ee5ad95d) · [Interactive case study on hackerbane.com](https://hackerbane.com/case-studies/mercedes-benz-odxtools#pr-558)

---

## 2. Cross-Platform PDX Auxiliary Paths and Escaped Short-Name Regex (PR #550)

<p align="center">
  <a href="https://hackerbane.com/case-studies/mercedes-benz-odxtools#pr-550">
    <img src="https://raw.githubusercontent.com/Oskii/Oskii/1dc76a39c4f16d6a6aca7d3104f9bbfde700129d/assets/mercedes-benz/pr-550-pdx-paths.png" width="100%" alt="PR #550 visual diagram: cross-platform PDX auxiliary paths and escaped short-name regex before vs after fix. Click to read the Hackerbane case study.">
  </a>
</p>

### What went wrong
When packing a `Database` into a `.pdx` ZIP archive, `write_pdx_file()` stripped auxiliary paths using host-specific `os.path.basename()`, and `Database.add_pdx_file()` iterated `pdx_zip.namelist()` without filtering directory entries:

1. **Backslash paths survived on Linux and macOS:** Because `os.path.basename` only splits on the host OS separator, Windows-style auxiliary entries such as `flash\firmware.bin` stayed unstripped in both the output ZIP central directory and `index.xml` on POSIX hosts.
2. **ZIP directory entries produced empty archive members:** Multi-folder PDX archives created with `zip -r` include explicit directory entries like `docs/`. `Database.add_pdx_file()` added `docs/` to `database.auxiliary_files`, and `os.path.basename("docs/")` returned `""`, writing an empty-named member into the ZIP and an empty `<FILE>` entry into `index.xml`.
3. **Unescaped `.` in `utils.is_short_name_path`:** `_short_name_path_pattern` was compiled as `[a-zA-Z0-9_]+(.[a-zA-Z0-9_]+)*`, leaving `.` unescaped so `is_short_name_path("abc/def")` and `is_short_name_path("abc\def")` returned `True` instead of requiring `.` separators per ISO 22901 section 7.3.13.3.

### How it was fixed
- Added `_auxiliary_member_name()` in `odxtools/writepdxfile.py` to normalize auxiliary paths across both `/` and `\`, reuse the normalized name for MIME detection and archive output, and raise `OdxError` for empty names, `.` / `..`, Windows drive-relative paths (`:`), or non-printable characters (`not zf_name.isprintable()`).
- Updated `Database.add_pdx_file()` in `odxtools/database.py` to iterate `pdx_zip.infolist()` and skip directory entries (`zip_info.is_dir()` or trailing `\`) so multi-folder PDX archives round-trip cleanly.
- Escaped the literal `.` in `utils._short_name_path_pattern` (`r"[a-zA-Z0-9_]+(\.[a-zA-Z0-9_]+)*"`).
- Added regression tests in [`tests/test_write_pdx_file.py`](https://github.com/mercedes-benz/odxtools/blob/e881c82ca5cdc77b9b1186651e4b1204dd98c6bc/tests/test_write_pdx_file.py#L116-L191) and [`tests/test_utils.py`](https://github.com/mercedes-benz/odxtools/blob/e881c82ca5cdc77b9b1186651e4b1204dd98c6bc/tests/test_utils.py) (all 418 tests passing across Ubuntu and Windows CI).

**Links:** [Merged PR #550](https://github.com/mercedes-benz/odxtools/pull/550) · [Commit `e881c82`](https://github.com/mercedes-benz/odxtools/commit/e881c82ca5cdc77b9b1186651e4b1204dd98c6bc) · [Case study on hackerbane.com](https://hackerbane.com/case-studies/mercedes-benz-odxtools#pr-550)

---

## 3. Duplicate Archive Member Collision Rejection (PR #585)

<p align="center">
  <a href="https://hackerbane.com/case-studies/mercedes-benz-odxtools#pr-585">
    <img src="https://raw.githubusercontent.com/Oskii/Oskii/1dc76a39c4f16d6a6aca7d3104f9bbfde700129d/assets/mercedes-benz/pr-585-duplicates.png" width="100%" alt="PR #585 visual diagram: duplicate PDX archive member collision detection before vs after fix. Click to read the Hackerbane case study.">
  </a>
</p>

### What went wrong
Because `write_pdx_file()` flattens auxiliary paths into the archive root alongside templates, generated ODX category files, and the root `index.xml` catalog, any naming collision went unchecked:

1. **Duplicate auxiliary basenames:** Two auxiliary files from different directories (such as `dir1/payload.bin` and `dir2\payload.bin`, or case-only variants `Payload.bin` and `payload.bin`) were both written into the ZIP with the same filename (emitting Python's `UserWarning: Duplicate name`) and duplicated in `index.xml`, causing silent last-write-wins overwrite on extraction.
2. **Root catalog collisions:** An auxiliary file in a subfolder named `docs/index.xml` flattened to `index.xml`, emitting a second `index.xml` alongside the root catalog.
3. **ODX category collisions:** An auxiliary file such as `extra/somersault.odx-d` could collide with a generated `.odx-*` category file.

### How it was fixed
- Added a local `register_member()` helper inside `write_pdx_file()` (`odxtools/writepdxfile.py`) that tracks every written archive member case-insensitively across template files, auxiliary files, and all 8 ODX category loops.
- Fails closed with `OdxError` if any non-catalog entry resolves to `index.xml` (case-insensitively) or duplicates an already-written archive member name, matching `Database.add_pdx_file()`'s case-insensitive `index.xml` matching and preventing Windows/macOS extraction overwrites.
- Added `TestWritePdxDuplicateMembers` in [`tests/test_write_pdx_file.py`](https://github.com/mercedes-benz/odxtools/blob/8abff038a3edbf8b955974a723c2706e74ef5dca/tests/test_write_pdx_file.py#L194-L244) covering exact duplicates, cross-platform `/` vs `\` duplicates, case-only collisions, `index.xml` / `INDEX.XML` collisions, and auxiliary-vs-category collisions (all 423 tests passing across Ubuntu and Windows CI).

**Links:** [Merged PR #585](https://github.com/mercedes-benz/odxtools/pull/585) · [Commit `8abff03`](https://github.com/mercedes-benz/odxtools/commit/8abff038a3edbf8b955974a723c2706e74ef5dca) · [Case study on hackerbane.com](https://hackerbane.com/case-studies/mercedes-benz-odxtools#pr-585)
