# Feature Specification: Run device quick actions off the GUI thread

## Overview

`kokertechdfs/ui/main_window.py:900` runs `res = self._callback("device.screenshot", {"serial": serial, "output_path": out_path})` inside the button's slot. Module actions go through `WorkerScheduler` in `kokertechdfs/workers.py`, so this is the one action path executed on the event loop. With a device attached — or one that has just gone unauthorized — the window, the device poller and the job monitor freeze until ADB returns, with no busy indicator.

## Goals

- Quick actions run on the same worker lane as module actions, and the window stays responsive while they do.

## Scope

**In:** `kokertechdfs/ui/main_window.py` and `tests/gui/test_gui_enhancements.py`.
**Out:** the screenshot/logcat engine actions and the scheduler's internals.

## Acceptance criteria

- [ ] `tests/gui/test_gui_enhancements.py` runs a blocking callback and asserts a `QTimer` still fires while the action is pending.
- [ ] A failure from the quick action reaches the same error surface module actions use.
- [ ] The button shows a busy state until the result arrives.
