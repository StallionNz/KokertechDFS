# Feature Specification: Key the authorization record to the action that ran

## Overview

`kokertechdfs/ui/module_window.py:561` gates the authorization record on `if self._current_action is not None and self._current_action.get("confirm"):`, while the action id it records comes from the finished job. `_current_action` follows the list selection, which stays clickable during a run. Selecting a non-confirm action mid-run means a confirm-gated exploitation completes with no authorization line in the trail, and the UI shows no error for it.

## Goals

- The record is written for the action that was dispatched, whatever the list shows when the job finishes.

## Scope

**In:** `kokertechdfs/ui/module_window.py`, the job/scheduler signal that carries the action, and `tests/gui/test_module_window_auth_record.py`.
**Out:** the engine-side authorization policy in `dfs/modules/exploitation/authorization.py`.

## Acceptance criteria

- [ ] `tests/gui/test_module_window_auth_record.py` changes the selection mid-run and asserts the recorded action is the dispatched one.
- [ ] A gated action with no confirm-flagged selection at finish time still writes its record.
- [ ] The record names the same action id the result belongs to.
