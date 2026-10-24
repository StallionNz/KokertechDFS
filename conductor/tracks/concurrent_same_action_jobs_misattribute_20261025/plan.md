# Implementation Plan: Tie each job row to its own run, not to its action id

**Track:** concurrent_same_action_jobs_misattribute_20261025
**Source finding:** UI-6 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing GUI test named in the finding's `Verify` line and confirm it fails for the stated reason.

## Phase 2: Change

- [ ] Carry a unique run id from the module window through `action_started`/`action_finished` and key the map by it.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; GUI tests need `QT_QPA_PLATFORM=offscreen`.

## Risks

- The job monitor's "cancel" path resolves a row back to an action; it must use the same run id or cancellation lands on the wrong run.
