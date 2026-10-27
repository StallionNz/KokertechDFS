# Implementation Plan: Run device quick actions off the GUI thread

**Track:** quick_actions_block_the_gui_thread_20261025
**Source finding:** UI-7 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write the failing GUI test named in the finding's `Verify` line and confirm it fails for the stated reason.

## Phase 2: Change

- [x] Send quick actions through the scheduler/worker lane used by module actions and set the busy indicator for their duration.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; GUI tests need `QT_QPA_PLATFORM=offscreen`.

## Risks

- The device panel disables its buttons while a device is unauthorized; the worker lane must respect the same guard rather than queueing work that cannot run.

## Phase log (2026-10-26)

Landed in `9fb585d` and never ticked. Device quick actions run on the worker lane the module actions use, with the busy indicator set for their duration, so the event loop keeps running while one executes.

Pinned by `tests/gui/test_main_window_job_runs.py`: `test_a_device_quick_action_does_not_block_the_event_loop`.
