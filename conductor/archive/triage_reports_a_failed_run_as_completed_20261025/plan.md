# Implementation Plan: Report the triage outcome from the stage results

**Track:** triage_reports_a_failed_run_as_completed_20261025
**Source finding:** UI-1 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write the failing GUI test named in the finding's `Verify` line and confirm it fails for the stated reason.

## Phase 2: Change

- [x] Count `ok=False` and unreached stages in `_on_all_completed` and render the status from those counts instead of the fixed success string.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; GUI tests need `QT_QPA_PLATFORM=offscreen`.

## Risks

- The export button must stay enabled for a failed run, so the summary of what did happen is still available.

## Phase log (2026-10-26)

Landed in `974d02a` and never ticked. `_on_all_completed` reads the stage
results: a run where nothing succeeded reports a failure count instead of
`✅ Rapid triage completed.`, a partly failed run names the stages that failed,
and a cancelled run says so and writes no summary. The export button stays
enabled in every outcome.

Pinned by `tests/gui/test_gui_enhancements.py`:
`test_all_failed_stages_report_a_failure`,
`test_partial_failure_names_the_failed_stage` and
`test_a_cancelled_run_writes_no_summary`.
