# Implementation Plan: Fetch one job with one query

**Track:** fetch_one_job_with_one_query_20261025
**Source finding:** PERF-8 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** unmeasured — measure first.

## Phase 1: Measure

- [ ] `timeit` `store.get_job(id)` on a 5,000-artifact store and record the per-call time; count the queries it issues.

## Phase 2: Change

- [ ] `SELECT * FROM jobs WHERE job_id = ?`, reconstruct the steps from `steps_json`, and leave the id counters untouched.

## Phase 3: Verify

- [ ] Re-run the same `timeit` and query count; record both beside the before numbers.
- [ ] Run the case-store and job tests, then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- The selected row must reconstruct exactly as `load_manifest` would — same JSON decoding, same defaults, same timestamp types — or callers comparing jobs will see a different object.
