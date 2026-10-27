# Feature Specification: Bound the number of archive members, not only their bytes

## Overview

`safe_extract_zip` at `dfs/core/path_safety.py:140` walks `for info in archive.infolist():` and writes one file per member under two byte ceilings only (`MAX_EXTRACT_ENTRY_BYTES` 512 MiB and `MAX_EXTRACT_TOTAL_BYTES` 4 GiB). A directory or an empty file costs zero bytes against either budget, so a crafted APK or device backup with millions of empty members passes both checks. The volume holding the case runs out of inodes or the run stalls for hours, and the partial extraction is left with no verdict describing it.

## Goals

- Add a member-count ceiling with the same error shape as the byte ceilings.
- Keep the refusal ahead of the write, so no member past the cap touches the disk.

## Scope

**In:** `dfs/core/path_safety.py` and every `safe_extract_zip` caller, which inherit the new ceiling.
**Out:** the byte ceilings and the per-entry size decision, which are already correct.

## Acceptance criteria

- [ ] `pytest tests/unit/test_archive_extraction_limits.py -k member_count` — a zip of 100,001 empty entries with a lowered cap raises `ValueError` naming the count.
- [ ] An archive at or below the cap still extracts completely.
