# Implementation Plan: Fetch one runtime session with one query

**Track:** fetch_one_runtime_session_with_one_query_20261025
**Source finding:** PERF-10 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** unmeasured — measure first.

## Phase 1: Measure

- [ ] `timeit` `store.get_runtime_session(id)` on a 5,000-artifact store and record the per-call time and query count.

## Phase 2: Change

- [ ] `SELECT * FROM runtime_sessions WHERE session_id = ?` with the same reconstruction `load_manifest` uses for scripts and timestamps.

## Phase 3: Verify

- [ ] Re-run the same `timeit` and query count; record both beside the before numbers.
- [ ] Run the case-store and runtime tests, then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- The reconstructed session must match the loaded one field for field; a missing JSON decode would drop a session's scripts silently.
