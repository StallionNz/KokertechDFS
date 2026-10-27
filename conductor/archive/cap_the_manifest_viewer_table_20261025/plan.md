# Implementation Plan: Cap the manifest viewer's artifact table

**Track:** cap_the_manifest_viewer_table_20261025
**Source finding:** PERF-7 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** measured 2026-10-26 — 1,709.7 ms and 35,000 items for 5,000 artifacts.

## Phase 1: Measure

- [x] Time `_build_artifacts_tab` with a 5,000-artifact manifest and record the row count and duration. — **1,709.7 ms** for the whole dialog construction, **5,000 rows** (35,000 `QTableWidgetItem`s).

## Phase 2: Change

- [x] Cap the initial fill at 500 rows with a `showing 500 of N` note, as the technical report caps its inventory table at 100, or move the table to a `QAbstractTableModel` that creates cells on demand.

## Phase 3: Verify

- [x] Re-time the same 5,000-artifact manifest; record the after row count and duration beside the before numbers. — **139.8 ms**, **500 rows**, note `500 of 5000 matching (5000 total) artifact(s)`.
- [x] Run the manifest-viewer GUI tests, then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- A cap applied after filtering would hide matches; the filter must run over all artifacts and the visible/`of N` counts must follow it.

## Phase log (2026-10-26)

Landed in `974d02a` and never ticked. `ARTIFACT_ROW_CAP = 500` bounds
`_populate_artifacts`, which receives the already-filtered list, so
`_filter_artifacts` still searches every artifact in `self._all_artifacts` and
the count label reports `min(matches, cap) of <matches> matching (<total> total)
artifact(s)` — a hit past the cap is found, and the note's numbers follow the
filter rather than the page.

Pinned by `tests/gui/test_manifest_viewer_integrity.py`:
`test_the_artifact_table_is_capped_with_a_visible_count`.

## Measurement (2026-10-26)

Same manifest file both sides: 5,000 artifact records, no evidence on disk (the
rows are what the table builds). Dialog constructed offscreen; the before column
comes from a worktree at `974d02a~1`, the after column from the current tree.

| Quantity | before (`974d02a~1`) | after |
|---|---|---|
| dialog construction | 1,709.7 ms | **139.8 ms** |
| rows built | 5,000 | **500** |
| count note | `5000 artifact(s)` | `500 of 5000 matching (5000 total) artifact(s)` |
