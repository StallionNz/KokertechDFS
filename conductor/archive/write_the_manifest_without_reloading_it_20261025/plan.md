# Implementation Plan: Write the manifest without reloading it first

**Track:** write_the_manifest_without_reloading_it_20261025
**Source finding:** PERF-6 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** unmeasured — measure first.

## Phase 1: Measure

- [x] Time 200 sequential `register_case_artifact` calls into a 2,000-artifact case and count `write_json` calls (200 today). — **17,475 ms** total, 87.4 ms each, **200** snapshot writes (measured 2026-10-26 against `HEAD`).

## Phase 2: Change

- [x] Load the manifest once and pass it to `write_manifest_snapshot` from `persist_job` and the session writer, and give the registration loop a batch entry point that registers N files and writes one snapshot.

## Phase 3: Verify

- [x] Re-run the 200-registration measurement; record the after count and time beside the before numbers. — `register_case_artifacts` with the same 200 files: **4,907 ms** total, 24.5 ms each, **1** snapshot write.
- [x] Run the case-store, artifact and `extract all` tests, then `ruff check`, `ruff format --check` and `ty check`. — `tests/unit/test_manifest_write_batching.py`, `test_case_store_queries.py`, `test_case_management_integrations.py`, `test_tui_callback_case_flows.py` and `test_cli_smoke.py` (the `extract all` path) pass; ruff, format and `ty` clean.

## Risks

- A snapshot held across several writes can drop a row another writer added in between. The batch entry point must be the only writer for its duration, and single writes must keep today's freshness guarantee.

## Phase log (2026-10-25)

`CaseStore.deferred_snapshot()` (a context manager) remembers the last snapshot a
write was asked for and writes once on the outermost exit; a block that raises
writes nothing, because the store transaction already rolled back.
`register_case_artifacts(*, case_dir, specs)` is the batch entry point — it
carries the manifest from one registration to the next and wraps the loop in
`deferred_snapshot`. `dfs_headless_cli/_extract_all.py` uses it instead of
registering each output in its own call. Single `register_case_artifact` calls
are unchanged and still write one snapshot each (pinned by
`test_separate_registrations_still_write_once_each`).

## Measurement (2026-10-26)

Same 2,000-artifact case copied for each run, 200 new output files registered,
`_case_store.write_json` wrapped to count snapshot writes. `HEAD` (`b63f255`)
imported from a worktree for the before column; the after column runs the code
under review.

| Quantity | before (`HEAD`), 200 single calls | after, one batch call |
|---|---|---|
| wall time | 17,475 ms | **4,907 ms** |
| per registration | 87.4 ms | **24.5 ms** |
| snapshot writes | 200 | **1** |

A loop that keeps calling the single-item function still pays one write per
item: the batch path is the fix, and `extract all` now takes it.
