# Implementation Plan: Confirm a reboot before the panel sends it

**Track:** reboot_has_no_confirmation_20261025
**Source finding:** UI-10 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing GUI test named in the finding's `Verify` line and confirm it fails for the stated reason.

## Phase 2: Change

- [ ] Ask for confirmation with `QMessageBox.question`, naming the device serial and target mode, before emitting `quickActionTriggered`.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; GUI tests need `QT_QPA_PLATFORM=offscreen`.

## Risks

- The other quick actions in the same menu must keep firing without a prompt; only the reboot entries gain one.
