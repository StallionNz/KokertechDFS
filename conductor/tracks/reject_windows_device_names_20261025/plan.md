# Implementation Plan: Reject Windows device names and trailing dots in archive members

**Track:** reject_windows_device_names_20261025
**Source finding:** SEC-6 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing test named in the finding's `Verify` line and confirm it fails for the stated reason: `assets/NUL` and `assets/x.` are accepted.

## Phase 2: Fix

- [ ] In `validate_archive_member`, reject a component whose stem is a reserved device name case-insensitively, and reject any component ending in `.` or a space, naming the component and the reason.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- Legitimate APKs contain names with dots inside them; anchor the trailing-dot check to the component's end and test a normal `name.ext` member.
