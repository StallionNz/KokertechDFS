# Implementation Plan: Run device quick actions off the GUI thread

**Track:** quick_actions_block_the_gui_thread_20261025
**Source finding:** UI-7 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing GUI test named in the finding's `Verify` line and confirm it fails for the stated reason.

## Phase 2: Change

- [ ] Send quick actions through the scheduler/worker lane used by module actions and set the busy indicator for their duration.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; GUI tests need `QT_QPA_PLATFORM=offscreen`.

## Risks

- The device panel disables its buttons while a device is unauthorized; the worker lane must respect the same guard rather than queueing work that cannot run.
