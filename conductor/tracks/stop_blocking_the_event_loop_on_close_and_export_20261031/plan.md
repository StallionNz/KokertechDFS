# Implementation Plan: Stop blocking the event loop when a window closes or a case exports

**Track:** stop_blocking_the_event_loop_on_close_and_export_20261031
**Source finding:** F-18, F-19 and F-20 in SCAN_REPORT_Dfs_20261031.md

## Phase 1: Red tests for the three paths

- [x] Task: Write a GUI test whose module lane sleeps 3 s: close the window and assert
      (a) a "finishing …" state is visible, (b) an event-loop timer keeps firing during
      the wait, (c) the lane is retained or stopped before the window is destroyed. It
      must fail today, where the loop is blocked and no state is shown.
      `test_closing_a_busy_window_shows_the_action_and_keeps_ticking`, red first with
      `0 ticks in 0.60s` — a `QTimer` cannot fire inside a blocking `lane.wait()`.
      The lane holds 0.6 s rather than 3 s: the defect is "the loop does not run at
      all", not "the wait is long", and the suite does not need three seconds to say so.
- [x] Task: Write a triage test whose stage sleeps 6 s: reject the dialog and assert the
      process survives, the worker is retained, and the log carries the reason. It must
      fail today, where `worker.wait(5000)` returns false and is discarded
      (`kokertechdfs/ui/triage_wizard.py:479`).
      `test_a_stage_that_outlives_the_wait_is_retained_not_destroyed`, red first with
      `AttributeError: ... has no attribute '_WORKER_WAIT_MS'`. The module constant is
      patched to 100 ms in the test; the behaviour is what happens when the wait
      expires, not how long it is.
- [x] Task: Write an export test that starts a bundle export over enough artifacts to take
      measurable time and asserts the event loop ticks and a progress line appears. It
      must fail today, where `export_case_bundle` runs in the slot
      (`kokertechdfs/ui/export_orchestrator.py:171`).
      `test_the_export_runs_on_a_worker_thread_and_reports_its_artifacts` (dispatch,
      progress, thread identity) and `tests/unit/test_bundle_export_partial.py`
      (the engine/wrapper contract: real counts, no published partial).

## Phase 2: Make the close path visible and cancellable

- [x] Task: Replace the bare `self._scheduler.shutdown()` in `closeEvent`
      (`kokertechdfs/ui/module_window.py:625`) with a shutdown that enters a "finishing
      <action> on <serial>…" state, pumps the event loop at the existing 25 ms cadence,
      and offers a cancel that asks the lane to stop between actions.
      `WorkerScheduler.begin_close()` / `finish_lanes(pump=…)` in
      `kokertechdfs/workers.py`; the window passes `_pump_during_close`
      (`check_idle()` + `processEvents()`), so results are still delivered and the
      window repaints. The cancel is `ModuleWindow.cancel_finishing()`, wired to a
      "Cancel queued actions" button that is only shown while the wait runs.
- [x] Task: Keep the wait (do not detach the lane — see the report's §8.2): a lane that
      outlasts the grace period is retained by the scheduler, and the window closes only
      once it is either stopped or handed to the retained set with the job row still
      visible.
      Retention moved to process scope (`workers.retain_lane` / `retained_lanes`): the
      old per-scheduler list died with the window whose lane it was protecting, which is
      the same abort the list exists to prevent. A lane still running after the escalated
      wait keeps the window open (`event.ignore()`) and `_await_lanes_timer` closes it
      when the action returns.
- [x] Task: Route `MainWindow.shutdown` (`kokertechdfs/ui/main_window.py:1455`) and the
      case-switch loop (`:1236-1238`) through the same path so quit and switch cannot
      block silently either.
      `MainWindow._close_module_windows()` names the running action in the status bar,
      closes each popup through its own pumped path, and forgets only windows that
      actually closed. The quick-action scheduler gets the same pump at quit.
      `test_quitting_keeps_the_loop_alive_while_a_popup_finishes`.
- [ ] Task: Conductor - User Manual Verification 'Visible close' (Protocol in workflow.md)

## Phase 3: Keep the triage worker alive

- [x] Task: Check the return value of `worker.wait(5000)` (`kokertechdfs/ui/triage_wizard.py:479`);
      when it is still running, park it in a retained set owned by the application
      rather than a dialog, and report in the dialog's log that the stage was still
      finishing when the examiner closed it.
      `_WORKER_WAIT_MS`, `retained_triage_workers()` and `_release_triage_worker()` live
      at module scope; the worker is re-parented to `None` so the dying dialog cannot
      take it down, and the warning names the stage (`_TriageWorker.current_stage_label`).
- [x] Task: Confirm the cancelled path still writes no `triage_summary_*.json`, preserving
      the existing contract that a cancelled run leaves no summary.
      `_stop_worker` sets `_cancelled` before the wait, and `_on_all_completed` returns
      before `_write_summary` for a cancelled run — unchanged, and the retained worker
      reaches that same branch when it finishes. Covered by the existing triage tests;
      the new test asserts the log says no summary is written.

## Phase 4: Export on a worker lane

- [x] Task: Move `export_case_bundle` (`kokertechdfs/ui/export_orchestrator.py:171`) and
      the report export beside it (`:113`) onto a worker lane, with the same job-row and
      busy-state treatment the module actions use (`kokertechdfs/ui/main_window.py:861`).
      Bundle export now runs on `_BundleExportWorker` (a `QThread` in the orchestrator);
      the same "Export Bundle" button becomes "Cancel export" while it runs, because the
      dialog is gone and the export must stay reachable. Single-file JSON/HTML/PDF export
      is left in the slot: it writes one already-computed result, it is not the hashing
      and deflating the finding measured, and moving it would be a second dispatch path
      for a flow this track did not produce evidence about.
- [x] Task: Report progress as `Exporting… (n of m artifacts)` from the export's own
      artifact count, and make cancel discard the partial archive instead of publishing
      it.
      The engine's `export_case_bundle` takes `progress` and `cancelled` and counts the
      artifacts it selected from the manifest (`dfs/core/_case_reporting.py`); the GUI
      wrapper writes `<output>.partial` and renames it only after the engine returns, so
      a cancel or a failure publishes nothing (`kokertechdfs/exports.py`). The cancel
      raises `ExportCancelled` — a distinct type from `ReportingError`, because a bundle
      the operator abandoned is not a case the reports refuse.
- [ ] Task: Conductor - User Manual Verification 'Export progress' (Protocol in workflow.md)

## Phase 5: Verify

- [x] Task: Re-run the three red tests: the close path is visible and the loop ticks, the
      triage worker is retained, the export reports progress and cancels cleanly.
      Green: `tests/gui/test_close_does_not_block_the_event_loop.py`,
      `tests/gui/test_triage_worker_lifetime.py`,
      `tests/gui/test_export_runs_off_the_gui_thread.py`,
      `tests/unit/test_bundle_export_partial.py`, plus the existing
      `tests/gui/test_bundle_export_banner.py` (now waits for the worker).
- [x] Task: Run `./.venv/Scripts/python.exe -m pytest tests/gui -q`, then `ruff check`,
      `ruff format --check` and `ty check`.
      `tests/gui`: 430 passed. `tests/gui/test_case_switch_dialog.py` stubs gained
      `finishing_summary()`/`is_finishing`, the two things `_close_module_windows` reads.
      The reporting and TUI callback suites that call `export_case_bundle` are green
      too, as are `tests/test_threading.py` and the two shutdown suites.
- [ ] Task: Conductor - User Manual Verification 'Event loop stays live' (Protocol in workflow.md)

## Risks

- A visible wait that can be cancelled must still stop the device call where the lane
  allows it; a cancel that only closes the window would recreate the defect this track
  fixes. Cancel stops at the action boundary — the running device call returns — and the
  window's own destroy is deferred until the lane is idle.
- The close path is shared by quit and case switch, so a regression here freezes the
  whole application rather than one window.
- Export progress needs a real artifact count; inventing one from rows rendered so far
  would repeat the cap-as-count defect recorded in F-5.
- The 2 s + 8 s schedule in `workers.py` was written to prevent destroying a running
  `QThread`; shortening it is not part of this track. It is unchanged — what changed is
  that the GUI keeps painting and offering Cancel while it elapses.
- A cancelled bundle export leaves no file at all: the operator who cancelled has to start
  again, which is the honest outcome. The partial archive is deleted rather than kept for
  inspection.
