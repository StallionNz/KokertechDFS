# Implementation Plan: Fetch one runtime session with one query

**Track:** fetch_one_runtime_session_with_one_query_20261025
**Source finding:** PERF-10 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** unmeasured — measure first.

## Phase 1: Measure

- [x] `timeit` `store.get_runtime_session(id)` on a 5,000-artifact store and record the per-call time and query count. — **77.6 ms** per call, **4** statements (best of 20 calls; measured 2026-10-26 against `HEAD`).

## Phase 2: Change

- [x] `SELECT * FROM runtime_sessions WHERE session_id = ?` with the same reconstruction `load_manifest` uses for scripts and timestamps.

## Phase 3: Verify

- [x] Re-run the same `timeit` and query count; record both beside the before numbers. — **1.9 ms** per call, **1** statement.
- [x] Run the case-store and runtime tests, then `ruff check`, `ruff format --check` and `ty check`. — `tests/unit/test_case_store_queries.py` and the runtime/session suites pass; ruff, format and `ty` clean.

## Risks

- The reconstructed session must match the loaded one field for field; a missing JSON decode would drop a session's scripts silently.

## Phase log (2026-10-25)

`get_runtime_session` is one indexed row mapped by `_runtime_session_from_row`,
which `load_manifest` also uses — `script_inventory_json` and `metadata_json` go
through the same `_json_load`, so scripts and timestamps decode identically on
both paths.

## Measurement (2026-10-26)

Same case as PERF-8 (5,000 artifacts, 50 jobs, 20 sessions); best of 20 calls per
version with the connection wrapped to count statements. `HEAD` (`b63f255`)
imported from a worktree for the before column.

| Quantity | before (`HEAD`) | after |
|---|---|---|
| `get_runtime_session` | 77.6 ms | **1.9 ms** |
| statements | 4 | **1** |
