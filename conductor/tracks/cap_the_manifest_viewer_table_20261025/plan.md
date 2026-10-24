# Implementation Plan: Cap the manifest viewer's artifact table

**Track:** cap_the_manifest_viewer_table_20261025
**Source finding:** PERF-7 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** unmeasured — measure first.

## Phase 1: Measure

- [ ] Time `_build_artifacts_tab` with a 5,000-artifact manifest and record the row count and duration.

## Phase 2: Change

- [ ] Cap the initial fill at 500 rows with a `showing 500 of N` note, as the technical report caps its inventory table at 100, or move the table to a `QAbstractTableModel` that creates cells on demand.

## Phase 3: Verify

- [ ] Re-time the same 5,000-artifact manifest; record the after row count and duration beside the before numbers.
- [ ] Run the manifest-viewer GUI tests, then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- A cap applied after filtering would hide matches; the filter must run over all artifacts and the visible/`of N` counts must follow it.
