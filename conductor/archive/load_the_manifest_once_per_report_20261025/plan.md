# Implementation Plan: Load the case manifest once per report

**Track:** load_the_manifest_once_per_report_20261025
**Source finding:** PERF-2 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** measured — see the phase log.

## Phase 1: Measure

- [x] Monkeypatch `dfs.modules.reporting.context.load_case_manifest` and
      `CaseStore.load_manifest`, call `build_report_context` on a seeded
      2,000-artifact case, and record the load count and the wall time.

## Phase 2: Change

- [x] Reuse the manifest in hand: `summarize_case_manifest(case_dir, _manifest=manifest)`, `case_evidence_inventory(case_dir, artifacts=manifest.artifacts)` and `case_integrity_report(case_dir, _manifest=manifest, _inventory=evidence_inventory)`; both `_manifest` parameters already exist.

## Phase 3: Verify

- [x] Re-run the same seeded case; record the after count beside the before count.
- [x] Run `tests/unit/test_reporting_html.py` and the report-context tests, then
      `ruff check`, `ruff format --check` and `ty check`.

## Risks

- A stale manifest passed into the integrity report would let a write that
  happened mid-render go unseen; the report path must load once at the start,
  exactly where it does today.

## Phase log (2026-10-26)

Landed in `9fb585d` and never ticked. `build_report_context` loads the manifest once and passes it to `summarize_case_manifest`, `case_evidence_inventory` and `case_integrity_report` through their existing `_manifest`/`artifacts`/`_inventory` parameters, and the bundle export reuses the inventory it already has.

Pinned by `tests/unit/test_case_reporting_optimization.py`: `test_build_report_context_loads_the_manifest_once` and `test_export_bundle_passes_manifest_to_report_functions`.

## Phase log (2026-10-27) — the measurement

Seeded case: `create_case_workspace` + 2,000 x `register_case_artifact`
(64-byte artifacts), venv Python 3.14.0, best of three runs, `time.perf_counter`,
loads counted by wrapping `load_case_manifest` in both
`dfs.modules.reporting.context` and `dfs.core._case_reporting`.

- before — the four independent loads the audit describes
  (`load_case_manifest`, `summarize_case_manifest`, `case_evidence_inventory`,
  `case_integrity_report`, each loading the store itself):
  **4 manifest loads, 5714.4 ms**
- after — `build_report_context(case_dir=...)`:
  **1 manifest load, 4090.3 ms**

So the change is **4 -> 1 loads and 1.40x on the report-context path**
(1.62 s saved) for this case.

Read the ratio carefully: 64-byte artifacts make the manifest re-decode the whole
cost, which is the best case for this change. On a case whose evidence is large
the hashing dominates the report and the saved 1.6 s becomes a smaller fraction
of the total — the absolute saving is what stays, and it grows with artifact
count rather than with exhibit size.
