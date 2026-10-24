# Implementation Plan: Keep the private evidence copy inside the case, not the system temp directory

**Track:** keep_evidence_copies_inside_the_case_20261025
**Source finding:** DIFF-3 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the child-process test: open a WAL database, kill the process during the read, then assert no `dfs-evidence-*` directory remains in the system temp directory. It fails today.

## Phase 2: Fix

- [ ] Create the copy under the case (using `dfs.core.security.secure_temp_dir`) when a case directory is known, and register the directory with `atexit` so an interrupted read is still cleaned up.

## Phase 3: Verify

- [ ] Re-run the new test and `tests/unit/test_sqlite_evidence_reads.py`.
- [ ] Run `ruff check`, `ruff format --check` and `ty check`.

## Risks

- Deleting the copy at process exit must not race a connection still in use; keep `close()` as the first cleanup and make the exit hook idempotent.
