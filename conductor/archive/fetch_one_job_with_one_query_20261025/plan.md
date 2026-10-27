# Implementation Plan: Fetch one job with one query

**Track:** fetch_one_job_with_one_query_20261025
**Source finding:** PERF-8 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** unmeasured — measure first.

## Phase 1: Measure

- [x] `timeit` `store.get_job(id)` on a 5,000-artifact store and record the per-call time; count the queries it issues. — **81.1 ms** per call, **4** statements (best of 20 calls; measured 2026-10-26 against `HEAD`).

## Phase 2: Change

- [x] `SELECT * FROM jobs WHERE job_id = ?`, reconstruct the steps from `steps_json`, and leave the id counters untouched.

## Phase 3: Verify

- [x] Re-run the same `timeit` and query count; record both beside the before numbers. — **1.9 ms** per call, **1** statement.
- [x] Run the case-store and job tests, then `ruff check`, `ruff format --check` and `ty check`. — `tests/unit/test_case_store_queries.py` and the case/job suites pass; ruff, format and `ty` clean.

## Risks

- The selected row must reconstruct exactly as `load_manifest` would — same JSON decoding, same defaults, same timestamp types — or callers comparing jobs will see a different object.

## Phase log (2026-10-25)

`get_job` is one indexed row (`SELECT * FROM jobs WHERE job_id = ?`) mapped by
`_job_from_row`, and `load_manifest` builds its job list through the same helper,
so the two paths cannot drift. Counters are untouched: the read path does not
call `_sync_counters`.

## Measurement (2026-10-26)

5,000-artifact case with 50 jobs and 20 runtime sessions; best of 20 calls per
version, statements counted by wrapping `CaseStore._connect`. `HEAD` (`b63f255`)
imported from a worktree for the before column.

| Quantity | before (`HEAD`) | after |
|---|---|---|
| `get_job` | 81.1 ms | **1.9 ms** |
| statements | 4 | **1** |

The one statement is the point: the old call rebuilt every artifact, job and
session in the case (three table scans plus the manifest hydration) to answer a
question about one row.
