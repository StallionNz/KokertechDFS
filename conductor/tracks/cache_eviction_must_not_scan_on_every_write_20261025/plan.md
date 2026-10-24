# Implementation Plan: Stop stat-ing the whole HTTP cache directory on every cache write

**Track:** cache_eviction_must_not_scan_on_every_write_20261025
**Source finding:** REPO-10 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Add the failing test from the `Verify` line: count directory scans across
      writes against a full cache and confirm the current code scans each time.

## Phase 2: Fix

- [ ] Evict only when the tracked entry count exceeds the limit by a margin, or
      evict from in-memory LRU state instead of re-stat-ing the directory.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`,
      `ruff format --check` and `ty check`.

## Risks

- A cache left over from a previous process has no in-memory state; the first
  write must still reconcile the real directory rather than trusting a counter
  that starts at zero.
