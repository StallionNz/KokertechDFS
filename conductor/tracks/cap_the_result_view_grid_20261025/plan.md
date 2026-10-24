# Implementation Plan: Cap the result grid before it builds a widget per cell

**Track:** cap_the_result_view_grid_20261025
**Source finding:** PERF-4 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** unmeasured — measure first.

## Phase 1: Measure

- [ ] Time `set_result` offscreen with 50,000 synthetic rows across 8 columns; record the duration and the peak item count.

## Phase 2: Change

- [ ] Render the first N rows (e.g. 2,000) with a `showing 2,000 of 50,000 — export for all rows` note, keep the export on the full payload, and leave the filter operating on the full record set rather than only the rendered page.

## Phase 3: Verify

- [ ] Re-run the same 50,000-row fixture; record the after duration and row count beside the before numbers.
- [ ] Run the result-view GUI tests, then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- A cap that the filter also respects would hide matching rows behind a partial page: the filter must search all records, then render the first N matches, and the count in the note must follow the filter.
