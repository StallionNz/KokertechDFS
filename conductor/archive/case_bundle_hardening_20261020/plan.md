# Implementation Plan: Case bundle hardening

Findings: F-4, F-17 (scan `SCAN_REPORT_Dfs_20261020.md` §4).
Ordering: second in the scan's execution order — it hardens the container that
later tracks read and export.

## Phase 1: A bundle cannot read outside its case

- [x] Task: Write the failing test first. Create a case with one job, point the
  job's `logs_path` at a file outside `case_dir` (a temporary file with known
  content), and assert `case_job_details(case_dir, job_id=...)` returns an empty
  `logs_tail` and a non-empty error. Confirm it fails today: the outside file's
  lines are returned.
- [x] Task: In `dfs/core/_case_jobs.py:_job_logs_tail` (`:100`), resolve
  `job.logs_path` against `case_dir` and reject absolute paths, `..` segments and
  escapes using `dfs.core.path_safety`; return `[]` plus an error entry rather
  than falling back to the raw path.
- [x] Task: Verify with the new test and with
  `pytest tests/unit/test_case_store.py -q`; then re-run the scan's §4 proof for
  F-4 (outside path returns no tail).
- [x] Task: Conductor - User Manual Verification 'Phase 1: A bundle cannot read outside its case' (Protocol in workflow.md)

## Phase 2: The authorisation trail is tamper-evident and travels with the case

- [x] Task: Write the failing tests in `tests/gui/test_auth_log.py`: (a) an
  appended record carries `prev_hash`/`entry_hash`; (b) editing one byte of an
  earlier line makes the reader report a verification failure naming that entry;
  (c) with a case workspace active, the returned path is inside `case_dir`.
- [x] Task: In `kokertechdfs/auth_log.py`, add the hash fields (`hashlib`, hashing
  the canonical JSON of the record including `prev_hash`) and choose the target
  path: `case_dir/logs/auth.jsonl` when a case is active, the existing per-user
  location otherwise; return the chosen path.
- [x] Task: Replace the swallow at `:104` with an explicit outcome: return the
  records plus an `ok`/`empty`/`failed` (or `verified`/`broken`) verdict, and
  distinguish a legacy file with no hash fields as `unverified`.
- [x] Task: Wire callers that display or export the trail to show the verdict, so
  a broken chain is visible rather than a shorter list. (No in-tree surface
  displays or exports the trail — see deviation 1; the verdict is carried on
  `AuthLogRead` for the consumer that adds one.)
- [x] Task: Verify: `pytest tests/gui/test_auth_log.py -q` and
  `pytest tests/unit/test_case_store.py -q`; then append a record with a case
  active and confirm the file path returned is under `case_dir/logs/`.
- [x] Task: Record both behaviours under `## [Unreleased]` in `CHANGELOG.md`.
- [x] Task: Conductor - User Manual Verification 'Phase 2: The authorisation trail is tamper-evident and travels with the case' (Protocol in workflow.md)


## Verification record (2026-10-21)

| Criterion | Command / test | Result |
|---|---|---|
| R1, outside path refused | `pytest tests/unit/test_case_log_paths.py -q` (`test_a_job_log_path_outside_the_case_is_refused`) | `logs_tail == []` and `logs_error` names "outside the case workspace" |
| R2, chain written | `pytest tests/gui/test_auth_log.py -q` (`test_records_are_chained`) | each appended record carries `prev_hash`/`entry_hash` |
| R2, edit and deletion detected | same (`test_edited_record_fails_verification`, `test_deleted_record_fails_verification`) | `failed` at the edited or deleted index |
| R2, legacy file cannot hide tampering | same (`test_a_legacy_record_may_not_hide_a_tampered_chain`) | tampered chained record fails at index 3 (D-3) |
| R3, case-local path | same (`test_case_dir_writes_inside_the_case`) | path is `<case>/logs/auth.jsonl`, inside the case |
| Regression | `pytest tests/gui/test_auth_log.py tests/unit/test_case_log_paths.py tests/unit/test_case_store.py -q` | 29 passed, exit 0 |
| Commits | `fc9ce12` (track), building on `caba97a` (D-1/D-2 store read) | |

### Deviation 1 — no in-tree consumer displayed the trail

`grep -rn "read_auth_records" --include=*.py` finds no production caller, so
"wire callers that display or export the trail" had no caller to wire. The
verdict travels on `AuthLogRead` (`status`/`error`/`broken_at`) and the
module docstring tells the next consumer to render it; the write side is
wired (the GUI passes `case_dir`). A display surface would be new work, not
this task.
