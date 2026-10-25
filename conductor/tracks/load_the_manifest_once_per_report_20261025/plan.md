# Implementation Plan: Load the case manifest once per report

**Track:** load_the_manifest_once_per_report_20261025
**Source finding:** PERF-2 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** unmeasured — measure first.

## Phase 1: Measure

- [ ] Monkeypatch `dfs.modules.reporting.context.load_case_manifest` and `CaseStore.load_manifest`, call `build_report_context` on a seeded 2,000-artifact case, and record the load count (four today) and the wall time.

## Phase 2: Change

- [x] Reuse the manifest in hand: `summarize_case_manifest(case_dir, _manifest=manifest)`, `case_evidence_inventory(case_dir, artifacts=manifest.artifacts)` and `case_integrity_report(case_dir, _manifest=manifest, _inventory=evidence_inventory)`; both `_manifest` parameters already exist.

## Phase 3: Verify

- [ ] Re-run the same seeded case; record the after count beside the before count.
- [x] Run `tests/unit/test_reporting_html.py` and the report-context tests, then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- A stale manifest passed into the integrity report would let a write that happened mid-render go unseen; the report path must load once at the start, exactly where it does today.

## Phase log (2026-10-26)

Landed in `9fb585d` and never ticked. `build_report_context` loads the manifest once and passes it to `summarize_case_manifest`, `case_evidence_inventory` and `case_integrity_report` through their existing `_manifest`/`artifacts`/`_inventory` parameters, and the bundle export reuses the inventory it already has.

Pinned by `tests/unit/test_case_reporting_optimization.py`: `test_build_report_context_loads_the_manifest_once` and `test_export_bundle_passes_manifest_to_report_functions`.

Phase 1 and the re-time box stay open: the load *count* is asserted by the test (one), but the before/after wall time on a seeded 2,000-artifact case was not taken, so no speed-up is claimed here.
