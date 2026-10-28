# Implementation Plan: Say the trail write failed instead of "Unexpected error"

**Track:** name_a_failed_audit_trail_write_20261025
**Source finding:** DIFF-5 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write a CLI test that runs an exploit action with an unwritable case directory and asserts the output names the case write; it fails today with "Unexpected error". — `test_the_cli_reports_a_trail_failure_by_its_message` in `tests/unit/test_exploit_case_audit.py` raises `AuditTrailError` through a real `DfsCommand`, which is the handler the audit named.

## Phase 2: Fix

- [x] Catch `AuditTrailError` beside `DfsError` in `DfsCommand.invoke` (or make it a `DfsError`) so its own message reaches Click, and state that the action ran while the record did not. — Taken the second way: `AuditTrailError` derives from `DfsError` in `dfs/core/exceptions.py`, so the existing ladder turns it into a Click error carrying its own text instead of "Unexpected error". The write site in `dfs/modules/exploitation/authorization.py` raises it as "the operation ran but its record could not be written to the case at …", which is the sentence the operator needs before repeating a deauthentication.

## Phase 3: Verify

- [x] Re-run the new test and `tests/unit/test_exploit_cli_wrappers.py`.
- [x] Run `ruff check`, `ruff format --check` and `ty check`.

## Risks

- The generic handler also covers unrelated failures; narrowing it must not turn an unexpected bug into a clean-looking message with a misleading cause. — The generic handler is untouched: only the exception's own ancestry moved, so anything that is not an `AuditTrailError` still reports "Unexpected error" and a crash report.

## Phase log (2026-10-28)

Landed in `9fb585d` ("land the third wave of the 2026-10-25 audit tracks") and never ticked, so the track read as open while the tree already behaved.

Verified on 2026-10-28: `test_exploit_case_audit.py`, `test_exploit_cli_wrappers.py` and `test_cli_instrumentation.py` — 53 passed, exit 0. The message the operator sees for a blocked case directory names the case write, and "Unexpected error" is gone from that path.
