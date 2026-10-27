# Implementation Plan: Give a directory pull the same partial-then-publish rule

**Track:** publish_directory_pulls_atomically_20261025
**Source finding:** DIFF-2 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Add a `pull_directory` twin of `test_a_failed_pull_file_leaves_no_truncated_image` in `tests/unit/test_adb_tcp_extractor_paths.py` with a fake adb that writes one file and returns non-zero; confirm it fails because the destination exists.

## Phase 2: Fix

- [x] Pull into `local_dir.with_name(f".{local_dir.name}.part")`, discard it on a non-zero exit or an exception, and `os.replace` it into place only after adb reports success.

## Phase 3: Verify

- [x] Re-run the new test and the rest of `tests/unit/test_adb_tcp_extractor_paths.py`.
- [x] Run `ruff check`, `ruff format --check` and `ty check`.

## Risks

- A pre-existing destination directory must not be silently replaced by `os.replace`, which fails on a non-empty directory; the failure path must discard the partial and leave the old directory alone.

## Phase log (2026-10-26)

Landed in `9fb585d` and never ticked. `pull_directory` (`dfs/modules/exploitation/adb_tcp/extractor.py`) transfers into `.<name>.part` beside the destination and publishes with one `os.replace` after adb reports success; a non-zero exit or an exception discards the partial and leaves any earlier tree alone.

Pinned by `tests/unit/test_adb_tcp_extractor_paths.py`: `test_a_failed_directory_pull_leaves_no_partial_tree` and `test_a_completed_directory_pull_publishes_the_tree`.
