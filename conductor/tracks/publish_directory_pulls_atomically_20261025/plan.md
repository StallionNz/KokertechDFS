# Implementation Plan: Give a directory pull the same partial-then-publish rule

**Track:** publish_directory_pulls_atomically_20261025
**Source finding:** DIFF-2 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Add a `pull_directory` twin of `test_a_failed_pull_file_leaves_no_truncated_image` in `tests/unit/test_adb_tcp_extractor_paths.py` with a fake adb that writes one file and returns non-zero; confirm it fails because the destination exists.

## Phase 2: Fix

- [ ] Pull into `local_dir.with_name(f".{local_dir.name}.part")`, discard it on a non-zero exit or an exception, and `os.replace` it into place only after adb reports success.

## Phase 3: Verify

- [ ] Re-run the new test and the rest of `tests/unit/test_adb_tcp_extractor_paths.py`.
- [ ] Run `ruff check`, `ruff format --check` and `ty check`.

## Risks

- A pre-existing destination directory must not be silently replaced by `os.replace`, which fails on a non-empty directory; the failure path must discard the partial and leave the old directory alone.
