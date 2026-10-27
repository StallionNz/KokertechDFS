# Feature Specification: Confirm a reboot before the panel sends it

## Overview

`kokertechdfs/ui/device_panel.py:286` adds `reboot_bootloader = menu.addAction("Reboot to Bootloader")`, and selecting it emits `self.quickActionTriggered.emit("reboot_bootloader", self._selected_serial)` with no confirmation, while `_enter_demo_mode` in the same file asks before a reversible change. Picking the item — or pressing Enter on it — drops the device into bootloader immediately, aborting any running pull or triage with no way back from the GUI.

## Goals

- An irreversible device action asks first, naming the device and the mode it will enter.

## Scope

**In:** `kokertechdfs/ui/device_panel.py` and `tests/gui/test_device_panel.py`.
**Out:** the engine's reboot action and the module window's own confirm flow.

## Acceptance criteria

- [ ] `tests/gui/test_device_panel.py` triggers the reboot action, declines the confirmation, and asserts no signal was emitted.
- [ ] Accepting the confirmation emits the action with the same serial and mode.
- [ ] The prompt names the device serial and the target mode.
