# Implementation Plan: Remove the partial when publishing fails

**Track:** discard_the_partial_when_publish_fails_20261025
**Source finding:** DIFF-8 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Add a test that monkeypatches `os.replace` to raise during a pull and asserts no file remains in the destination; it fails today.

## Phase 2: Fix

- [x] Wrap the `os.replace` in `try: … except BaseException: discard_partial_transfer(partial); raise`, matching the guarded transfer call above it.

## Phase 3: Verify

- [x] Re-run the new test and `tests/unit/test_adb.py`.
- [x] Run `ruff check`, `ruff format --check` and `ty check`.

## Risks

- Discarding on a publish failure must not delete a destination written by an earlier successful pull; only the `.part` path is removed.

## Phase log (2026-10-26)

Landed in `9fb585d` and never ticked. The publish is wrapped in `try: … except BaseException: discard_partial_transfer(partial); raise`, so a failed rename removes only the `.part` path and never the destination an earlier pull wrote.

Pinned by `tests/unit/test_adb_tcp_extractor_paths.py`: `test_a_publish_failure_removes_the_partial_tree`.
