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

## Extension (2026-10-28)

The sentence above about a cache left by an earlier process was describing intent,
not the code: `_disk_entries` started at `0` in every new process, so the first
write trusted a directory it had never looked at. A cache left at the limit took
another whole limit of writes before the first scan, and a directory left
oversized by an older limit stayed oversized until the counter crossed it a second
time.

`_disk_entries` is now `int | None`, `None` meaning "this process has not listed
the directory yet"; `_count_disk_entries()` lists it once, before the first write
is added, and the count then grows and is re-synced by eviction as before. That is
one `iterdir()` per process, not part of the per-write path the track removed.
Pinned by
`test_a_cache_left_by_an_earlier_process_is_counted_before_the_next_write`: seven
files inherited against a limit of five were pruned on the first write, where the
old code left eight. Dynamic imports and patch-by-string suites aside, this is the
only place the counter is read.
