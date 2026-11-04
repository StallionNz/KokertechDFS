# Implementation Plan: Rapid Triage must dispatch actions that exist

**Track:** triage_must_dispatch_actions_that_exist_20261101
**Source finding:** ENHANCE-2 in conductor/audits/ADVISORY_Dfs_20261031.md

## Phase 1: Red test

- [x] Task: Add `test_every_triage_stage_dispatches_an_action_that_exists` to `tests/gui/test_gui_enhancements.py`, checking every stage id against `build_action_registry()`.

## Phase 2: Point the stages at real handlers

- [x] Task: Re-read the handlers behind each candidate id: `security.app_sweep` takes a serial and sweeps installed packages, which is what the stage described; `security.attack_surface` needs a package, APK or artifacts path and is not a sweep.
- [x] Task: Dispatch `security.app_sweep` for stage 3 and remove the stage whose only candidate (`crypto.wallets`) needs a `path` the wizard cannot supply; the module docstring says so.
- [x] Task: Update the wizard's completion test from `5` stages to `4`.

## Phase 3: Verify

- [x] Task: `tests/gui/test_gui_enhancements.py` exit 0 (20 passed).
