# Implementation Plan: Wire the device quick actions to actions that exist

**Track:** wire_the_device_quick_actions_20261031
**Source finding:** F-17 in SCAN_REPORT_Dfs_20261031.md

## Phase 1: Prove the buttons are dead

- [x] Task: Write a GUI test that drives the device panel's Shot action through the real
      action registry (`build_tui_callback`, not the fake callback at
      `tests/gui/test_main_window_job_runs.py:24`) and asserts the result is not an
      `Unsupported action` error. It must fail with that message before any change.
      `tests/gui/test_quick_actions_reach_the_registry.py`, verified red by stashing
      the three changed files: all eight tests failed, six of them on the missing ids.
- [x] Task: Extend the same test to assert that a job row exists for the run.

## Phase 2: Dispatch actions that exist

- [x] Task: Replace `device.screenshot`, `device.logcat` and `device.reboot` in
      `kokertechdfs/ui/main_window.py:953,956,970` with actions the registry
      implements — `device.shell` with `screencap`, `logcat` and `reboot`, or new
      registered actions if `device.shell` cannot express them without widening its
      own contract. The three are now registered actions: a screenshot is a device
      write plus an adb pull plus a case registration, none of which `device.shell`
      can perform, so its contract would have had to grow.
- [x] Task: Write the screenshot where the examiner expects it: inside the active
      case, registered through `register_case_artifact`; otherwise an absolute path
      that the status message names (`kokertechdfs/ui/main_window.py:951`).

## Phase 3: Make the run visible

- [x] Task: Register a job row for a quick action the way the module path does at
      `kokertechdfs/ui/main_window.py:861`, so the job monitor shows the run.
- [x] Task: Hold `StatusBar.set_busy` for the lane's lifetime — the method at
      `kokertechdfs/ui/status_bar.py:224` has no caller today — and clear it when the
      lane drains.
- [x] Task: Make a failure persist until dismissed and name the error, instead of the
      three-second `set_error(..., duration_ms=3000)` at
      `kokertechdfs/ui/main_window.py:990`; keep a success message that names the path
      written.

## Phase 4: Verify

- [x] Task: Re-run `./.venv/Scripts/python.exe -m pytest tests/gui -k quick_action -q`
      and `./.venv/Scripts/python.exe -m pytest tests/gui -q` — both green (432 passed).
- [x] Task: Run the covering unit tests for the registry and the capability catalog,
      then `ruff check`, `ruff format --check` and `ty check`.
- [x] Task: Catalogue the three actions so no surface is missing them: rows in
      `dfs-tui/src/app/catalog/core.rs` (with descriptions, help text and capability
      claims), then regenerate the field specs, the capability catalogue and
      `docs/MODULES_REFERENCE.md` (15 modules, 122 actions). Pinned by
      `device_quick_actions_are_catalogued_with_their_own_fields`, which fails with
      the rows removed.
- [ ] Task: Conductor - User Manual Verification 'Make the run visible'
      (Protocol in workflow.md)

## Risks

- `device.shell` takes a command string; using it for `reboot` bypasses whatever
  confirmation the action already documents, so the confirmation dialog must stay in
  the GUI layer and the test must show the action is only dispatched after Yes.
- The frozen bundle ships this window; a crash in the quick-action path reaches users
  who cannot read a traceback. Keep the dispatch inside the existing worker lane.
- A screenshot written outside the case must not be registered, and the message must
  say so rather than implying the evidence is filed.
