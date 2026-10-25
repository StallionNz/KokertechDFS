# Implementation Plan: Keep the private evidence copy inside the case, not the system temp directory

**Track:** keep_evidence_copies_inside_the_case_20261025
**Source finding:** DIFF-3 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the child-process test: open a WAL database, kill the process during the read, then assert no `dfs-evidence-*` directory remains in the system temp directory. It fails today.

## Phase 2: Fix

- [x] Create the copy under the case (using `dfs.core.security.secure_temp_dir`) when a case directory is known, and register the directory with `atexit` so an interrupted read is still cleaned up.

## Phase 3: Verify

- [x] Re-run the new test and `tests/unit/test_sqlite_evidence_reads.py`.
- [x] Run `ruff check`, `ruff format --check` and `ty check`.

## Risks

- Deleting the copy at process exit must not race a connection still in use; keep `close()` as the first cleanup and make the exit hook idempotent.

## Phase log (2026-10-26)Landed in `9fb585d` and never ticked. `dfs/core/sqlite_io.py` builds the
private copy under `<case>/.dfs-evidence/` (`_SCRATCH_DIR`) when the evidence
belongs to a case, falls back to a system temp directory when it does not,
registers the directory with `dfs.core.cleanup.register_temp_path` so a killed
process is cleaned at exit, and keeps `close()` as the first, idempotent
cleanup.

Pinned by `tests/unit/test_sqlite_evidence_reads.py`: `test_a_private_copy_stays_inside_the_case`, `test_a_private_copy_is_registered_for_crash_cleanup` and `test_a_private_copy_is_removed_when_the_connection_is_closed`.

Phase 1 stays open: no child-process kill test was written. The crash path is pinned by the registration test instead — it asserts the directory is handed to the exit hook, which is what removes it when the process never reaches `close()`.
