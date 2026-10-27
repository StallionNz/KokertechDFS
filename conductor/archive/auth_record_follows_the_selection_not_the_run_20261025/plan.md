# Implementation Plan: Key the authorization record to the action that ran

**Track:** auth_record_follows_the_selection_not_the_run_20261025
**Source finding:** UI-4 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write the failing GUI test named in the finding's `Verify` line and confirm it fails for the stated reason.

## Phase 2: Change

- [x] Capture the dispatched action dict on the job (or through the scheduler signal) and use it for the confirm check and the record.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; GUI tests need `QT_QPA_PLATFORM=offscreen`.

## Risks

- The scheduler is shared with every module action; carrying the dict must not change the signal signature other widgets connect to.

## Phase log (2026-10-26)

Landed in `9fb585d` and never ticked. The authorization record is built from the action dict captured for the dispatched run rather than from the current selection, so changing the selection mid-run cannot attribute the record to a different action.

Pinned by `tests/gui/test_module_window_auth_record.py`: `test_the_record_names_the_action_that_ran_not_the_selection`.
