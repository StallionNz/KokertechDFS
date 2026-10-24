# Implementation Plan: Compare the record without re-serialising the whole manifest

**Track:** compare_the_record_without_reserialising_it_20261025
**Source finding:** PERF-9 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** unmeasured — measure first.

## Phase 1: Measure

- [ ] Time `case_integrity_report` on a seeded 5,000-artifact case and count `json.dumps` calls on the manifest.

## Phase 2: Change

- [ ] Normalise the store manifest once into JSON-safe primitives without the dumps/loads round trip and compare it with the parsed file, or persist a digest of the snapshot and compare digests.

## Phase 3: Verify

- [ ] Re-time the same seeded case; record the after numbers beside the before numbers, and re-check a drifted manifest still reports `in_sync: false` with its reason.
- [ ] Run the case-integrity, event-chain and reporting tests, then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- `default=str` and dict ordering are load-bearing: a normaliser that differs from the JSON encoding could flip `in_sync` for a healthy case, which is the worst possible failure mode here.
