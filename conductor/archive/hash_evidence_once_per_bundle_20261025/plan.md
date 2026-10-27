# Implementation Plan: Hash each artifact once per bundle export

**Track:** hash_evidence_once_per_bundle_20261025
**Source finding:** PERF-3 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** measured — see the phase log.

## Phase 1: Measure

- [x] Count `sha256_file` calls while `export_case_bundle` runs on a three-artifact
      case; record the count and the wall time.

## Phase 2: Change

- [x] Give `generate_case_chain_of_custody` an `_inventory` parameter and pass `integrity["artifacts"]` from `export_case_bundle`, as `case_integrity_report` already does internally.

## Phase 3: Verify

- [x] Re-run the same three-artifact export; record the after count beside the before count.
- [x] Run the bundle-export and chain-of-custody tests, then `ruff check`,
      `ruff format --check` and `ty check`.

## Risks

- The chain builder may rely on a digest it computes itself for artifacts whose recorded digest is missing; reuse must keep the `unverified`/`external` handling identical.

## Phase log (2026-10-26)

Landed in `9fb585d` and never ticked. `export_case_bundle` passes `integrity["artifacts"]` into `generate_case_chain_of_custody` as `_inventory`, so each artifact is hashed once for the report and the chain uses the same inventory the bundle export already holds.

Pinned by `tests/unit/test_case_reporting_optimization.py`: `test_bundle_export_hashes_each_artifact_once`.

## Phase log (2026-10-27) — the measurement

Three artifacts of 8 MiB each, `sha256_file` wrapped in
`dfs.core._case_reporting` to count reads, venv Python 3.14.0.

- before — the same pair the export used to run, without a shared inventory
  (`case_integrity_report(case_dir)` then
  `generate_case_chain_of_custody(case_dir)`):
  **6 `sha256_file` calls, 216.1 ms**
- after — the same pair with the inventory reused
  (`generate_case_chain_of_custody(case_dir, _inventory=integrity["artifacts"])`):
  **3 calls, 109.3 ms**
- after, end to end (`export_case_bundle`, which also writes the zip):
  **3 calls, 134.3 ms**

So **6 -> 3 hashes and 1.98x on the integrity-plus-custody pair**, and the export
reads 24 MiB instead of 48 MiB for this case. The saving is proportional to
exhibit size, not artifact count: on 100 GB of registered evidence the export
stops reading 100 GB twice, which is where the finding's cost actually is.
