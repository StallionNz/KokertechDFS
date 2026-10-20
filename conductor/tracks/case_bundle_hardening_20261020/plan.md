# Implementation Plan: Case bundle hardening

Findings: F-4, F-17 (scan `SCAN_REPORT_Dfs_20261020.md` §4).
Ordering: second in the scan's execution order — it hardens the container that
later tracks read and export.

## Phase 1: A bundle cannot read outside its case

- [ ] Task: Write the failing test first. Create a case with one job, point the
  job's `logs_path` at a file outside `case_dir` (a temporary file with known
  content), and assert `case_job_details(case_dir, job_id=...)` returns an empty
  `logs_tail` and a non-empty error. Confirm it fails today: the outside file's
  lines are returned.
- [ ] Task: In `dfs/core/_case_jobs.py:_job_logs_tail` (`:100`), resolve
  `job.logs_path` against `case_dir` and reject absolute paths, `..` segments and
  escapes using `dfs.core.path_safety`; return `[]` plus an error entry rather
  than falling back to the raw path.
- [ ] Task: Verify with the new test and with
  `pytest tests/unit/test_case_store.py -q`; then re-run the scan's §4 proof for
  F-4 (outside path returns no tail).
- [ ] Task: Conductor - User Manual Verification 'Phase 1: A bundle cannot read outside its case' (Protocol in workflow.md)

## Phase 2: The authorisation trail is tamper-evident and travels with the case

- [ ] Task: Write the failing tests in `tests/gui/test_auth_log.py`: (a) an
  appended record carries `prev_hash`/`entry_hash`; (b) editing one byte of an
  earlier line makes the reader report a verification failure naming that entry;
  (c) with a case workspace active, the returned path is inside `case_dir`.
- [ ] Task: In `kokertechdfs/auth_log.py`, add the hash fields (`hashlib`, hashing
  the canonical JSON of the record including `prev_hash`) and choose the target
  path: `case_dir/logs/auth.jsonl` when a case is active, the existing per-user
  location otherwise; return the chosen path.
- [ ] Task: Replace the swallow at `:104` with an explicit outcome: return the
  records plus an `ok`/`empty`/`failed` (or `verified`/`broken`) verdict, and
  distinguish a legacy file with no hash fields as `unverified`.
- [ ] Task: Wire callers that display or export the trail to show the verdict, so
  a broken chain is visible rather than a shorter list.
- [ ] Task: Verify: `pytest tests/gui/test_auth_log.py -q` and
  `pytest tests/unit/test_case_store.py -q`; then append a record with a case
  active and confirm the file path returned is under `case_dir/logs/`.
- [ ] Task: Record both behaviours under `## [Unreleased]` in `CHANGELOG.md`.
- [ ] Task: Conductor - User Manual Verification 'Phase 2: The authorisation trail is tamper-evident and travels with the case' (Protocol in workflow.md)
