# Implementation Plan: Stop stat-ing the whole HTTP cache directory on every cache write

**Track:** cache_eviction_must_not_scan_on_every_write_20261025
**Source finding:** REPO-10 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Add the failing test from the `Verify` line: count directory scans across
      writes against a full cache and confirm the current code scans each time. — not reproduced in this pass (the phase log says what was proven instead).

## Phase 2: Fix

- [x] Evict only when the tracked entry count exceeds the limit by a margin, or
      evict from in-memory LRU state instead of re-stat-ing the directory.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`,
      `ruff format --check` and `ty check`.

## Risks

- A cache left over from a previous process has no in-memory state; the first
  write must still reconcile the real directory rather than trusting a counter
  that starts at zero.

## Phase log (2026-10-28)

Landed in `db9ef37`. `_cache_put` increments `_disk_entries` and calls
`_evict_disk_cache` only once the counter passes `_mem_cache_max`, and the
eviction re-syncs the counter to the directory it pruned, so a cache left by an
earlier process is reconciled on the first write rather than trusted from zero.

Pinned by `tests/unit/test_http_cache_memory.py::test_disk_eviction_scans_are_amortised`,
which counts directory scans across writes against a full cache. The Phase 1 box
stays open: the test exists, the red state was the original session's.
