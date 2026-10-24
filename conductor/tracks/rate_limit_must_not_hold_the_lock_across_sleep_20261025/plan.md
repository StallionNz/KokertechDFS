# Implementation Plan: Stop holding the HTTP rate-limit lock while sleeping

**Track:** rate_limit_must_not_hold_the_lock_across_sleep_20261025
**Source finding:** REPO-6 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Add the concurrent-host test from the `Verify` line and confirm both
      threads today finish no faster than the sum of their waits.

## Phase 2: Fix

- [ ] Compute the wait under the lock, release it, sleep, then re-acquire to
      record the new timestamp; or keep one lock and timer per host.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`,
      `ruff format --check` and `ty check`.

## Risks

- Releasing the lock between compute and record lets two callers to the same
  host sleep at once; the same-host interval must still be enforced by a
  reservation recorded before the sleep.
