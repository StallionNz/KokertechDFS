# Feature Specification: Rapid Triage must dispatch actions that exist

## Overview

`kokertechdfs/ui/triage_wizard.py` staged `security.sweep` and `crypto.wallet`.
Neither is a registry action: `security.sweep` appears nowhere else in the tree,
and the wallet handler answers `crypto.wallets`
(`dfs_headless_cli/_tui_callback_crypto.py:151`). Two of the wizard's five
checks therefore failed on every run, and the operator found out by watching
them fail.

Found as `ENHANCE-2` in `conductor/audits/ADVISORY_Dfs_20261031.md`.

## Goals

- Every stage names an action the registry implements, pinned by a test.
- No stage promises a scan the wizard cannot parameterise.

## Scope

**In:** `TRIAGE_STAGES` and the module docstring in
`kokertechdfs/ui/triage_wizard.py`; the GUI test that asserts the run's stage
count.

**Out:** the wizard's layout, its summary writer (ENHANCE-8 covers that), and
the registry.

## Acceptance criteria

- [x] Every `TRIAGE_STAGES` entry's `action_id` exists in
      `build_action_registry().actions()`.
- [x] The app-sweep stage dispatches `security.app_sweep`, the device sweep.
- [x] A stage that cannot run for want of a parameter is not staged. The wallet
      stage is gone: `crypto.wallets` requires a local database `path`
      (`dfs_headless_cli/_tui_callback_crypto.py:152`) that a serial-based wizard
      never has, so renaming the id would have swapped one dead stage for
      another. Restoring it means registering a device-side action.
