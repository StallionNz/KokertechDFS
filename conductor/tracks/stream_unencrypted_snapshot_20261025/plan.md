# Implementation Plan: Stream the unencrypted snapshot instead of reading it whole

**Track:** stream_unencrypted_snapshot_20261025
**Source finding:** SEC-8 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing test named in the finding's `Verify` line and confirm it fails for the stated reason: the peak allocation tracks the tar's size.

## Phase 2: Fix

- [ ] Replace `write_bytes(read_bytes())` with `shutil.copyfile(local_tar, output_path)` (or a chunked loop), and unlink the partial destination when the copy raises.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- The cleanup must not delete a snapshot that completed before the failure, so unlink only the path this call created.
