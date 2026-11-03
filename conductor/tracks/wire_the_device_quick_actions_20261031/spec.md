# Feature Specification: Wire the device quick actions to actions that exist

## Overview

The device panel's three quick actions dispatch action ids the registry does not
implement. `kokertechdfs/ui/main_window.py:953,956,970` send `device.screenshot`,
`device.logcat` and `device.reboot`; the action table carries only `device.connect`,
`device.info`, `device.list` and `device.shell`
(`dfs_headless_cli/action_capability_catalog.py:199-214`,
`dfs_headless_cli/actions/registry.py:88-90`), and an unknown id is answered with
`ActionResult(ok=False, error="Unsupported action: …")`
(`dfs_headless_cli/actions/registry.py:258-259`). Every press therefore fails.

The failure is also invisible. `_start_quick_action` enqueues at
`kokertechdfs/ui/main_window.py:980` without the `register_job` call the module path
uses at `:861`, so the job monitor never receives a row; the outcome is shown by
`set_error(..., duration_ms=3000)` at `:990`, so the banner erases itself in three
seconds; and `StatusBar.set_busy` (`kokertechdfs/ui/status_bar.py:224`) has no caller
outside tests, so there is no busy indicator during a real run. Reboot first asks the
examiner to confirm a destructive operation, which is then rejected by the registry.
With no active case the screenshot path is a bare filename relative to the frozen
executable's working directory (`kokertechdfs/ui/main_window.py:951`).

The GUI suite cannot see any of this because it drives a fake callback
(`tests/gui/test_main_window_job_runs.py:24`).

## Goals

- Make Shot, Logcat and Reboot dispatch actions the registry implements.
- Make a running and a failed quick action visible for as long as it matters.

## Scope

**In:** `kokertechdfs/ui/main_window.py` (the three dispatches, the enqueue and the
outcome handler), the registry and capability catalog entries for the actions they are
wired to, and the GUI tests that drive quick actions.

**Out:** the device panel's button layout, the bookmark quick action, and the module
lane's scheduler behaviour.

## Acceptance criteria

- [x] Each of the three buttons dispatches an action id the registry implements —
      `device.shell` with `screencap`, `logcat` or `reboot`, or a newly registered
      action — and a test dispatches through the real registry rather than a fake
      callback. Done by registering the three as real actions
      (`dfs_headless_cli/_tui_callback_core.py`), because a screenshot needs a pull
      and a case registration that `device.shell` cannot express; every test in
      `tests/gui/test_quick_actions_reach_the_registry.py` goes through
      `build_tui_callback` and all eight failed before the change.
- [x] A quick action registers a job row that the job monitor displays for the run.
- [x] A visible busy state holds for the lane's lifetime and clears when it drains.
- [x] A failure persists until dismissed and names the error; a success names the
      absolute path it wrote.
- [x] When a case is active, the screenshot is written inside the case and registered
      in its manifest; when none is active, the path chosen is absolute and stated.
