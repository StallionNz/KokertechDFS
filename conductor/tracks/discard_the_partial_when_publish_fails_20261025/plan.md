# Implementation Plan: Remove the partial when publishing fails

**Track:** discard_the_partial_when_publish_fails_20261025
**Source finding:** DIFF-8 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Add a test that monkeypatches `os.replace` to raise during a pull and asserts no file remains in the destination; it fails today.

## Phase 2: Fix

- [ ] Wrap the `os.replace` in `try: … except BaseException: discard_partial_transfer(partial); raise`, matching the guarded transfer call above it.

## Phase 3: Verify

- [ ] Re-run the new test and `tests/unit/test_adb.py`.
- [ ] Run `ruff check`, `ruff format --check` and `ty check`.

## Risks

- Discarding on a publish failure must not delete a destination written by an earlier successful pull; only the `.part` path is removed.
