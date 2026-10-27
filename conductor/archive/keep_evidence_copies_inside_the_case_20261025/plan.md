# Implementation Plan: Keep the private evidence copy inside the case, not the system temp directory

**Track:** keep_evidence_copies_inside_the_case_20261025
**Source finding:** DIFF-3 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write the child-process test: open a WAL database, kill the process during the read, then assert no `dfs-evidence-*` directory remains in the system temp directory. It fails today.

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

### Phase 1 closed (2026-10-28)

`test_a_killed_read_leaves_no_evidence_copy_in_the_temp_directory` in
`tests/unit/test_sqlite_evidence_reads.py` runs a reader in a child process, waits
for it to open the WAL evidence, and then `kill()`s it with the copy still open.

Red state, produced by forcing `_private_copy_dir` back to the pre-fix
system-temp form and running the new test:

```text
AssertionError: a live read put the evidence copy in temp: {'dfs-evidence-js0040h5'}
```

Green with the code as it stands: 5 passed in the module. `%TEMP%` gains nothing,
and the only leftover is `<case>/.dfs-evidence/read-*/` — inside the custody
boundary, and the test asserts it is there so the case cannot pass by making no
copy at all.

The exit hook is deliberately not what this test pins: `kill()` is
`TerminateProcess` on Windows and SIGKILL on POSIX, so no cleanup hook runs. What
protects the crash path is *where* the copy is made, which is why the assertion
is about the location rather than about cleanup having happened.

Limitation worth naming: nothing sweeps a `read-*` directory a killed run leaves
inside the case. It is findable, it is inside the case, and it is not in the
manifest or a bundle — a later track could register stale scratch dirs on the next
open of the same case.
