# Implementation Plan: Bound the number of archive members, not only their bytes

**Track:** cap_archive_member_count_20261025
**Source finding:** SEC-5 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing test named in the finding's `Verify` line and confirm it fails for the stated reason: 100,001 empty members extract without complaint under the lowered cap.

## Phase 2: Fix

- [ ] Add `MAX_EXTRACT_ENTRIES` (e.g. 100,000), checked before each member is written, raising `ValueError` that names the cap and the offending member.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- Real device backups with many small files must stay under the ceiling; pick the number from the largest realistic case and record the choice in the constant's comment.
