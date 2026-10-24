# Implementation Plan: Stop resetting an indicator's first_seen on every feed sync

**Track:** feed_sync_must_not_reset_first_seen_20261025
**Source finding:** REPO-3 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Add the two-import test from the `Verify` line and confirm the stored
      `first_seen` moves to the second timestamp.

## Phase 2: Fix

- [ ] Replace `INSERT OR REPLACE` with `INSERT ... ON CONFLICT(ioc) DO UPDATE
      SET kind = excluded.kind, source = excluded.source`, leaving
      `first_seen` as stored.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`,
      `ruff format --check` and `ty check`.

## Risks

- Callers that relied on the row being replaced wholesale (for example a
  changed primary key shape) must be checked; the schema is unchanged by this
  fix.
