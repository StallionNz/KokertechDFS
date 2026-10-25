# Implementation Plan: Hash each artifact once per bundle export

**Track:** hash_evidence_once_per_bundle_20261025
**Source finding:** PERF-3 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** unmeasured — measure first.

## Phase 1: Measure

- [ ] Count `sha256_file` calls while `export_case_bundle` runs on a three-artifact case; record the count (six today) and the wall time.

## Phase 2: Change

- [x] Give `generate_case_chain_of_custody` an `_inventory` parameter and pass `integrity["artifacts"]` from `export_case_bundle`, as `case_integrity_report` already does internally.

## Phase 3: Verify

- [ ] Re-run the same three-artifact export; record the after count beside the before count.
- [x] Run the bundle-export and chain-of-custody tests, then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- The chain builder may rely on a digest it computes itself for artifacts whose recorded digest is missing; reuse must keep the `unverified`/`external` handling identical.

## Phase log (2026-10-26)

Landed in `9fb585d` and never ticked. `export_case_bundle` passes `integrity["artifacts"]` into `generate_case_chain_of_custody` as `_inventory`, so each artifact is hashed once for the report and the chain uses the same inventory the bundle export already holds.

Pinned by `tests/unit/test_case_reporting_optimization.py`: `test_bundle_export_hashes_each_artifact_once`.

Phase 1 and the re-time box stay open: the `sha256_file` count is pinned by that test, but the before/after wall time of a three-artifact export was not measured here.
