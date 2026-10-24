# Implementation Plan: Load the case manifest once per report

**Track:** load_the_manifest_once_per_report_20261025
**Source finding:** PERF-2 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** unmeasured — measure first.

## Phase 1: Measure

- [ ] Monkeypatch `dfs.modules.reporting.context.load_case_manifest` and `CaseStore.load_manifest`, call `build_report_context` on a seeded 2,000-artifact case, and record the load count (four today) and the wall time.

## Phase 2: Change

- [ ] Reuse the manifest in hand: `summarize_case_manifest(case_dir, _manifest=manifest)`, `case_evidence_inventory(case_dir, artifacts=manifest.artifacts)` and `case_integrity_report(case_dir, _manifest=manifest, _inventory=evidence_inventory)`; both `_manifest` parameters already exist.

## Phase 3: Verify

- [ ] Re-run the same seeded case; record the after count beside the before count.
- [ ] Run `tests/unit/test_reporting_html.py` and the report-context tests, then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- A stale manifest passed into the integrity report would let a write that happened mid-render go unseen; the report path must load once at the start, exactly where it does today.
