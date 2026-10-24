# Implementation Plan: Hash each artifact once per bundle export

**Track:** hash_evidence_once_per_bundle_20261025
**Source finding:** PERF-3 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** unmeasured — measure first.

## Phase 1: Measure

- [ ] Count `sha256_file` calls while `export_case_bundle` runs on a three-artifact case; record the count (six today) and the wall time.

## Phase 2: Change

- [ ] Give `generate_case_chain_of_custody` an `_inventory` parameter and pass `integrity["artifacts"]` from `export_case_bundle`, as `case_integrity_report` already does internally.

## Phase 3: Verify

- [ ] Re-run the same three-artifact export; record the after count beside the before count.
- [ ] Run the bundle-export and chain-of-custody tests, then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- The chain builder may rely on a digest it computes itself for artifacts whose recorded digest is missing; reuse must keep the `unverified`/`external` handling identical.
