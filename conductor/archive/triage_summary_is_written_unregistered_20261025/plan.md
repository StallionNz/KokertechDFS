# Implementation Plan: Register the triage summary it writes into the case

**Track:** triage_summary_is_written_unregistered_20261025
**Source finding:** UI-3 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write the failing GUI test named in the finding's `Verify` line and confirm it fails for the stated reason.

## Phase 2: Change

- [x] Replace the bare `write_text` with `register_case_artifact` (category `triage-summary`, source `gui.triage`) and report a registration failure instead of logging success.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; GUI tests need `QT_QPA_PLATFORM=offscreen`.

## Risks

- A case-less triage run has nothing to register into; that path must keep writing the file without claiming it was filed.

## Phase log (2026-10-26)

Landed in `974d02a` and never ticked. `kokertechdfs/ui/triage_wizard.py:432-438`
writes the summary and then registers it with
`register_case_artifact(..., category="triage-summary", source_command="gui.triage")`,
so it reaches `case_manifest.json`, the integrity report and an exported bundle;
a registration failure is reported in the dialog instead of being logged as a
successful save, and a run with no case still writes the file without claiming
it was filed.

Pinned by `tests/gui/test_gui_enhancements.py`:
`test_a_successful_run_registers_the_summary_in_the_case` and — added on
2026-10-26, because the failure half of the change was implemented but untested —
`test_a_registration_failure_is_reported_not_logged_as_saved`, which makes the
registration raise and asserts the log says it could not register and never
claims the summary was filed.
