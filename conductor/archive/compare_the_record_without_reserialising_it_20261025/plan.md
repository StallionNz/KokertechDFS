# Implementation Plan: Compare the record without re-serialising the whole manifest

**Track:** compare_the_record_without_reserialising_it_20261025
**Source finding:** PERF-9 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** unmeasured — measure first.

## Phase 1: Measure

- [x] Time `case_integrity_report` on a seeded 5,000-artifact case and count `json.dumps` calls on the manifest. — the manifest comparison lives in `case_record_sync_status`, so that is what was timed: **182.5 ms** and **3 `json.dumps` calls** per call on a 5,000-artifact case (measured 2026-10-26 against `HEAD`).

## Phase 2: Change

- [x] Normalise the store manifest once into JSON-safe primitives without the dumps/loads round trip and compare it with the parsed file, or persist a digest of the snapshot and compare digests.

## Phase 3: Verify

- [x] Re-time the same seeded case; record the after numbers beside the before numbers, and re-check a drifted manifest still reports `in_sync: false` with its reason. — **159.7 ms** and **0 `json.dumps` calls**; the drift case is pinned by `test_a_drifted_snapshot_is_still_out_of_sync`.
- [x] Run the case-integrity, event-chain and reporting tests, then `ruff check`, `ruff format --check` and `ty check`. — `tests/unit/test_case_reporting_optimization.py`, `test_case_event_chain.py`, `test_record_verdict_surfaces.py` and `tests/unit/test_reporting_html.py` pass; ruff, format and `ty` clean.

## Risks

- `default=str` and dict ordering are load-bearing: a normaliser that differs from the JSON encoding could flip `in_sync` for a healthy case, which is the worst possible failure mode here.

## Phase log (2026-10-25)

`case_record_sync_status` in `dfs/core/_case_reporting.py` no longer calls
`json.dumps` or `json.loads` on the store-side manifest. `_jsonable` walks the
dataclasses into the shapes `json.loads` produced — dicts for dataclasses and
mappings (keys through `_json_key`, which reproduces json's `true`/`false`/
`null`/number spelling), lists for sequences, and `str()` for a leaf JSON cannot
carry, exactly what `default=str` did. The file is still read once and parsed;
the verdict, the reason strings and the missing/unreadable branches are
unchanged.

Tests in `tests/unit/test_case_reporting_optimization.py`:
`test_the_in_memory_normalisation_matches_a_json_round_trip` (the equivalence
guard the risk above asks for), `test_the_record_comparison_does_not_serialise_the_manifest`
(patches `json.dumps` to raise), `test_a_drifted_snapshot_is_still_out_of_sync`
and `test_a_missing_snapshot_reports_the_missing_reason`.

## Measurement (2026-10-26)

5,000-artifact case (`CASE-PERF-5000`), `case_record_sync_status` called three
times per version, best time kept; `json.dumps` counted by wrapping it for the
duration of the calls. `HEAD` (`b63f255`) imported from a worktree for the
before column.

| Quantity | before (`HEAD`) | after |
|---|---|---|
| `case_record_sync_status` | 182.5 ms | **159.7 ms** |
| `json.dumps` calls | 3 | **0** |

The 12 % wall-time difference is inside the noise of reading and parsing the
manifest; the serialisation is gone by construction (the test patches
`json.dumps` to raise), and the remaining cost is the one file read the track
deliberately kept.
