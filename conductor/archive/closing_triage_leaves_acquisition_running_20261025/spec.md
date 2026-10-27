# Feature Specification: Stop the acquisition when the triage dialog is closed

## Overview

`kokertechdfs/ui/triage_wizard.py:382` calls `self._worker.cancel()` and `self._worker.wait(1500)`, but the worker checks `_is_cancelled` only between stages (`:143`). The dialog defines no `closeEvent` or `reject` override, so the title-bar X closes it without cancelling or waiting at all. Closing during `device.info` or `credentials.wifi` leaves the acquisition running against a device the operator believes was released, and the summary is still written into the case.

## Goals

- Closing the dialog, by either route, stops the run before the next engine call and leaves no summary behind.

## Scope

**In:** `kokertechdfs/ui/triage_wizard.py`, its worker loop, and the triage cases in `tests/gui/test_gui_enhancements.py`.
**Out:** the cancel semantics of the engine actions themselves.

## Acceptance criteria

- [ ] A GUI test closes the dialog during a sleeping callback and asserts no further action is called and no `triage_summary_*.json` is written.
- [ ] The cancel flag is consulted before each engine call, not only between stages.
- [ ] The title-bar close and the Close button take the same path.
