# Implementation Plan: Stop blocking the event loop when a window closes or a case exports

**Track:** stop_blocking_the_event_loop_on_close_and_export_20261031
**Source finding:** F-18, F-19 and F-20 in SCAN_REPORT_Dfs_20261031.md

## Phase 1: Red tests for the three paths

- [ ] Task: Write a GUI test whose module lane sleeps 3 s: close the window and assert (a) a "finishing …" state is visible, (b) an event-loop timer keeps firing during the wait, (c) the lane is retained or stopped before the window is destroyed. It must fail today, where the loop is blocked and no state is shown.
- [ ] Task: Write a triage test whose stage sleeps 6 s: reject the dialog and assert the process survives, the worker is retained, and the log carries the reason. It must fail today, where `worker.wait(5000)` returns false and is discarded (`kokertechdfs/ui/triage_wizard.py:479`).
- [ ] Task: Write an export test that starts a bundle export over enough artifacts to take measurable time and asserts the event loop ticks and a progress line appears. It must fail today, where `export_case_bundle` runs in the slot (`kokertechdfs/ui/export_orchestrator.py:171`).

## Phase 2: Make the close path visible and cancellable

- [ ] Task: Replace the bare `self._scheduler.shutdown()` in `closeEvent` (`kokertechdfs/ui/module_window.py:625`) with a shutdown that enters a "finishing <action> on <serial>…" state, pumps the event loop at the existing 25 ms cadence, and offers a cancel that asks the lane to stop between actions.
- [ ] Task: Keep the wait (do not detach the lane — see the report's §8.2): a lane that outlasts the grace period is retained by the scheduler, and the window closes only once it is either stopped or handed to the retained set with the job row still visible.
- [ ] Task: Route `MainWindow.shutdown` (`kokertechdfs/ui/main_window.py:1455`) and the case-switch loop (`:1236-1238`) through the same path so quit and switch cannot block silently either.
- [ ] Task: Conductor - User Manual Verification 'Visible close' (Protocol in workflow.md)

## Phase 3: Keep the triage worker alive

- [ ] Task: Check the return value of `worker.wait(5000)` (`kokertechdfs/ui/triage_wizard.py:479`); when it is still running, park it in a retained set owned by the application rather than a dialog, and report in the dialog's log that the stage was still finishing when the examiner closed it.
- [ ] Task: Confirm the cancelled path still writes no `triage_summary_*.json`, preserving the existing contract that a cancelled run leaves no summary.

## Phase 4: Export on a worker lane

- [ ] Task: Move `export_case_bundle` (`kokertechdfs/ui/export_orchestrator.py:171`) and the report export beside it (`:113`) onto a worker lane, with the same job-row and busy-state treatment the module actions use (`kokertechdfs/ui/main_window.py:861`).
- [ ] Task: Report progress as `Exporting… (n of m artifacts)` from the export's own artifact count, and make cancel discard the partial archive instead of publishing it.
- [ ] Task: Conductor - User Manual Verification 'Export progress' (Protocol in workflow.md)

## Phase 5: Verify

- [ ] Task: Re-run the three red tests: the close path is visible and the loop ticks, the triage worker is retained, the export reports progress and cancels cleanly.
- [ ] Task: Run `./.venv/Scripts/python.exe -m pytest tests/gui -q`, then `ruff check`, `ruff format --check` and `ty check`.
- [ ] Task: Conductor - User Manual Verification 'Event loop stays live' (Protocol in workflow.md)

## Risks

- A visible wait that can be cancelled must still stop the device call where the lane allows it; a cancel that only closes the window would recreate the defect this track fixes.
- The close path is shared by quit and case switch, so a regression here freezes the whole application rather than one window.
- Export progress needs a real artifact count; inventing one from rows rendered so far would repeat the cap-as-count defect recorded in F-5.
- The 2 s + 8 s schedule in `workers.py` was written to prevent destroying a running `QThread`; shortening it is not part of this track.
