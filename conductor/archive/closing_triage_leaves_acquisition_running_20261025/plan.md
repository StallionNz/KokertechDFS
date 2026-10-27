# Implementation Plan: Stop the acquisition when the triage dialog is closed

**Track:** closing_triage_leaves_acquisition_running_20261025
**Source finding:** UI-2 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write the failing GUI test named in the finding's `Verify` line and confirm it fails for the stated reason.

## Phase 2: Change

- [x] Check `_is_cancelled` before each engine call, add a `closeEvent`/`reject` override that cancels and waits, and disconnect the worker once the dialog is closed.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; GUI tests need `QT_QPA_PLATFORM=offscreen`.

## Risks

- A blocking wait on the GUI thread while the worker finishes can freeze the window; prefer signalling and finishing the close on the worker's `finished` signal.

## Phase log (2026-10-26)

Landed in `974d02a` and never ticked. The worker consults `_is_cancelled`
before each stage *and* before each engine call inside a stage, so a close
during `device.info` stops before the next action. `closeEvent` and `reject`
both route through the same cancel path, and a cancelled run writes no
`triage_summary_*.json`.

The Risk above is still partly open by design: the close path calls
`worker.wait(5000)` on the GUI thread, so a callback that ignores the cancel
flag for more than five seconds can stall the window for that long. Shorter than
the acquisition it replaces, and bounded — but it is a wait, not the
`finished`-signal handshake the risk prefers.

Pinned by `tests/gui/test_gui_enhancements.py`:
`test_closing_the_dialog_sets_the_cancel_flag` and
`test_a_cancelled_run_writes_no_summary`.
