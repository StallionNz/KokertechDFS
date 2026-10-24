# Implementation Plan: Report the triage outcome from the stage results

**Track:** triage_reports_a_failed_run_as_completed_20261025
**Source finding:** UI-1 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing GUI test named in the finding's `Verify` line and confirm it fails for the stated reason.

## Phase 2: Change

- [ ] Count `ok=False` and unreached stages in `_on_all_completed` and render the status from those counts instead of the fixed success string.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; GUI tests need `QT_QPA_PLATFORM=offscreen`.

## Risks

- The export button must stay enabled for a failed run, so the summary of what did happen is still available.
