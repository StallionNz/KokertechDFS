# Specification: Case bundle hardening

## Overview

A case bundle is the unit this product hands to a second examiner, and two paths
trust it more than they should. `_job_logs_tail` reads whatever path the
manifest's `job.logs_path` names, so a bundle authored elsewhere can make the
operator's job view display an arbitrary file on their workstation
(`dfs/core/_case_jobs.py:107`). Separately, the record proving that a high-risk
action was authorised is written outside the case entirely, unhashed, and its
reader swallows decode errors (`kokertechdfs/auth_log.py:44`, `:104`) — so the
one audit trail that covers live exploitation cannot travel with the case and can
be edited into looking shorter than it was.

## Problem and evidence

- **F-4** — `dfs/core/_case_jobs.py:107` builds `pathlib.Path(job.logs_path)` and
  reads it at `:110`. The value originates in `case_manifest.json`, which
  `_manifest_from_json` accepts as-is (`dfs/core/_case_store.py:74`). Nothing
  resolves it against `case_dir` and nothing rejects absolute or `..` paths,
  though `dfs.core.path_safety` and `case_output_path` already exist for exactly
  that purpose.
- **F-17** — `kokertechdfs/auth_log.py:44` returns
  `Path.home() / "Documents" / "KokertechDFS" / "auth-log.jsonl"`; records are
  appended as plain JSONL with no chaining and no signature, and
  `read_auth_records` swallows `json.JSONDecodeError` and `OSError` at `:104`, so
  a truncated file reads back as fewer records with no indication that anything
  was lost.

## Requirements

1. **R1 (F-4)** — `job.logs_path` is resolved relative to `case_dir` and rejected
   when it escapes: absolute paths, `..` segments and symlink escapes all yield
   no tail and a recorded error, not file contents.
2. **R2 (F-4)** — a regression test writes a manifest whose `logs_path` points at
   a file outside the case and asserts that `case_job_details` returns an empty
   tail plus an error the operator can see.
3. **R3 (F-17)** — each auth record carries `prev_hash` and `entry_hash` over its
   own canonical JSON, so a deleted, reordered or edited line is detectable on
   read.
4. **R4 (F-17)** — when a case is active, the auth log is written inside that
   case (e.g. `logs/auth.jsonl`) so it travels with the bundle; with no case the
   existing per-user location remains, and the chosen path is reported.
5. **R5 (F-17)** — `read_auth_records` returns an explicit outcome
   (`ok`/`empty`/`failed` or a verification verdict) instead of silently
   dropping unreadable lines; a broken chain is surfaced, not truncated.

## Acceptance criteria

- R1/R2: a job whose `logs_path` is outside `case_dir` produces
  `logs_tail == []` and a non-empty error/verdict; the same job with an in-case
  path still returns its lines. Pinned by a test in `tests/unit/test_case_store.py`
  (or a new `tests/unit/test_case_job_logs_path.py`) that fails before the change.
- R3/R5: appending a record then editing one byte of an earlier line makes the
  reader report a verification failure naming the broken entry; appending with no
  case active still works and reports its path.
- R4: with a case workspace active, `append_auth_record` writes under
  `case_dir/logs/` and `git status`/the case manifest show no file outside the
  case unchanged; the returned path is inside `case_dir`.
- All of: `pytest tests/unit/test_case_store.py tests/gui/test_auth_log.py -q`
  exits 0.

## Non-functional bounds

- Reading the auth log stays O(file size) and memory-bounded per line; verification
  must not re-read the file per record.
- No new dependency: hashing uses `hashlib`, path checks use `dfs.core.path_safety`.
- Existing auth-log files stay readable: a file with no `prev_hash` fields reads
  as `legacy`/`unverified` rather than failing hard.

## Out of scope

- Signing auth records with an examiner key (the custody chain has signing
  helpers; wiring them here is a separate decision).
- Encrypting the auth log.
- Changing the location of job logs that the tool itself writes — those already
  live under `logs/jobs/`; this track only refuses to follow a path elsewhere.
