# Implementation Plan: Stop the acquisition when the triage dialog is closed

**Track:** closing_triage_leaves_acquisition_running_20261025
**Source finding:** UI-2 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing GUI test named in the finding's `Verify` line and confirm it fails for the stated reason.

## Phase 2: Change

- [ ] Check `_is_cancelled` before each engine call, add a `closeEvent`/`reject` override that cancels and waits, and disconnect the worker once the dialog is closed.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; GUI tests need `QT_QPA_PLATFORM=offscreen`.

## Risks

- A blocking wait on the GUI thread while the worker finishes can freeze the window; prefer signalling and finishing the close on the worker's `finished` signal.
