# Implementation Plan: Write the snapshot key with owner-only permissions

**Track:** restrict_snapshot_key_permissions_20261025
**Source finding:** SEC-2 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing test named in the finding's `Verify` line and confirm it fails for the stated reason: the key file is group/world readable under the test umask.

## Phase 2: Fix

- [ ] Create the key with `os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)` and write through that descriptor, keeping the Windows path on the inherited profile ACL.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- An existing key file must not be silently truncated; handle `FileExistsError` the way the current overwrite behaviour expects.
