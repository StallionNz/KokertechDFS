# Implementation Plan: Key the authorization record to the action that ran

**Track:** auth_record_follows_the_selection_not_the_run_20261025
**Source finding:** UI-4 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing GUI test named in the finding's `Verify` line and confirm it fails for the stated reason.

## Phase 2: Change

- [ ] Capture the dispatched action dict on the job (or through the scheduler signal) and use it for the confirm check and the record.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; GUI tests need `QT_QPA_PLATFORM=offscreen`.

## Risks

- The scheduler is shared with every module action; carrying the dict must not change the signal signature other widgets connect to.
