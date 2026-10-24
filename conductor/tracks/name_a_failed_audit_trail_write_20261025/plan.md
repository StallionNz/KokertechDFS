# Implementation Plan: Say the trail write failed instead of "Unexpected error"

**Track:** name_a_failed_audit_trail_write_20261025
**Source finding:** DIFF-5 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write a CLI test that runs an exploit action with an unwritable case directory and asserts the output names the case write; it fails today with "Unexpected error".

## Phase 2: Fix

- [ ] Catch `AuditTrailError` beside `DfsError` in `DfsCommand.invoke` (or make it a `DfsError`) so its own message reaches Click, and state that the action ran while the record did not.

## Phase 3: Verify

- [ ] Re-run the new test and `tests/unit/test_exploit_cli_wrappers.py`.
- [ ] Run `ruff check`, `ruff format --check` and `ty check`.

## Risks

- The generic handler also covers unrelated failures; narrowing it must not turn an unexpected bug into a clean-looking message with a misleading cause.
