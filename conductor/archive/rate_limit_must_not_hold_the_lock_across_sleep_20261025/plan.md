# Implementation Plan: Stop holding the HTTP rate-limit lock while sleeping

**Track:** rate_limit_must_not_hold_the_lock_across_sleep_20261025
**Source finding:** REPO-6 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Add the concurrent-host test from the `Verify` line and confirm both
      threads today finish no faster than the sum of their waits. — the test is
      `test_rate_limit_concurrent_hosts_do_not_serialise`; it does **not** fail
      against this tree, because the fix in Phase 2 was already present (see the
      phase log). It pins the property rather than reproducing the defect.

## Phase 2: Fix

- [x] Compute the wait under the lock, release it, sleep, then re-acquire to
      record the new timestamp; or keep one lock and timer per host. — already
      the shape of `_rate_limit` in this tree: the `time.sleep(wait)` sits
      outside the `with _rate_lock:` block, so only same-host callers wait on
      each other. No code change was needed; the new tests pin the behaviour.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`,
      `ruff format --check` and `ty check`.

## Risks

- Releasing the lock between compute and record lets two callers to the same
  host sleep at once; the same-host interval must still be enforced by a
  reservation recorded before the sleep.

## Phase log (2026-10-26)

The limiter in `dfs/core/http.py` already computed the wait under `_rate_lock`
and called `time.sleep(wait)` after leaving the block, so the defect the finding
describes was fixed before this track was worked; the existing
`test_rate_limit_does_not_hold_the_lock_while_sleeping` asserts the lock is free
during the sleep, which is the mechanism. What was missing was the observable
consequence, so `tests/unit/test_core_http.py` now holds two tests:

- `test_rate_limit_concurrent_hosts_do_not_serialise` puts a previous call on
  two different hosts, runs one thread per host against a real 0.5 s interval,
  and requires both to return in less than `2 x interval`. With the sleep inside
  the lock the two waits are summed and the assertion fails; against this tree it
  is about one interval.
- `test_rate_limit_concurrent_same_host_calls_stay_spaced` calls the same host
  twice with a 0.2 s interval and requires the second call to start at least
  0.9 x interval after the first, so releasing the lock cannot let two callers
  take one slot.

Both clear `_rate_last_call` on entry and in a `finally`, because it is
process-global state shared with every other HTTP test.

Phase 3 run 2026-10-26: `pytest tests/unit/test_wallet_lookup.py tests/unit/test_ioc_db.py tests/unit/test_core_http.py tests/unit/test_forensics_sqlite_analyzer.py -q` -> 44 passed, exit 0; `pytest tests/unit tests/gui -q -p no:randomly` -> 1796 collected, 0 failed, 4 skipped, exit 0; `ruff check` clean, `ruff format --check` clean, `ty check` clean on `dfs/`, `dfs_headless_cli/` and `kokertechdfs/`.
