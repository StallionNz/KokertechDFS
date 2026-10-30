# Feature Specification: Stop blocking the event loop when a window closes or a case exports

## Overview

Three paths in the desktop shell do unbounded work on the GUI thread.
`kokertechdfs/ui/module_window.py:625` calls `_scheduler.shutdown()` inside
`closeEvent`, and `kokertechdfs/workers.py:76-77` waits `_SHUTDOWN_GRACE_MS = 2000`
then `_SHUTDOWN_ESCALATED_WAIT_MS = 8000` per lane before retaining it; quit
(`kokertechdfs/ui/main_window.py:1455`) and the case-switch loop (`:1236-1238`) take
the same path, so N open windows with in-flight device calls freeze the UI for up to
ten seconds each, serially. `kokertechdfs/ui/triage_wizard.py:479` calls
`worker.wait(5000)` and **discards the result**, while the worker is parented to the
dialog (`:341`) and the caller holds only a local reference, so a stage that outlives
five seconds is destroyed with a live `QThread` — the interpreter-abort failure
`workers.py` was written to prevent for module lanes.
`kokertechdfs/ui/export_orchestrator.py:171` calls `export_case_bundle(...)` directly
in the button's slot (`:113` does the same for report generation), hashing every
registered artifact and deflating the ZIP while the event loop is stopped.

The report's §8.2 records the resolved position on the close path, against a proposal
to detach the lane: **keep the wait, make it visible and cancellable**. A detached
lane would keep a rooted device call writing into a case with no window, no job row
and no way to cancel, and the examiner would believe they had cancelled it.

## Goals

- Make closing a window, quitting and switching a case visibly finish in-flight work
  and allow it to be cancelled, without freezing the event loop or orphaning a thread.
- Keep the triage worker alive when its five-second wait expires, so a slow stage
  cannot take the process down with it.
- Move bundle and report export off the GUI thread, with progress and a cancel that
  discards the partial output.

## Scope

**In:** `kokertechdfs/ui/module_window.py` (close path), `kokertechdfs/workers.py`
(the shutdown contract), `kokertechdfs/ui/triage_wizard.py` (worker lifetime),
`kokertechdfs/ui/export_orchestrator.py` (export dispatch) and the `MainWindow`
paths that close windows in a loop.

**Out:** the worker lane's concurrency model and the device poller, which already
coalesce correctly; any change to what export writes; any new dock or dialog.

## Acceptance criteria

- [ ] A test with a lane that sleeps longer than the grace period shows a visible
      "finishing <action> on <serial>…" state, keeps the event loop ticking, and
      offers a cancel that stops the lane between actions.
- [ ] Quitting and switching a case take the same visible path; no window is destroyed
      while its lane still runs.
- [ ] A triage stage that outlives `worker.wait(5000)` leaves the process alive and the
      worker retained, with the reason reported in the dialog's log.
- [ ] Export runs on a worker lane, reports `Exporting… (n of m artifacts)`, and a
      cancel removes the partial file instead of publishing it.
- [ ] `pytest tests/gui/test_module_window.py tests/gui/test_bundle_export_filters.py -q`
      passes, and `ruff check`, `ruff format --check` and `ty check` are clean.
