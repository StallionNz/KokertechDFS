# Implementation Plan: Register the triage summary it writes into the case

**Track:** triage_summary_is_written_unregistered_20261025
**Source finding:** UI-3 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing GUI test named in the finding's `Verify` line and confirm it fails for the stated reason.

## Phase 2: Change

- [ ] Replace the bare `write_text` with `register_case_artifact` (category `triage-summary`, source `gui.triage`) and report a registration failure instead of logging success.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; GUI tests need `QT_QPA_PLATFORM=offscreen`.

## Risks

- A case-less triage run has nothing to register into; that path must keep writing the file without claiming it was filed.
