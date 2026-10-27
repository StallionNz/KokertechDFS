# Implementation Plan: Cap the result grid before it builds a widget per cell

**Track:** cap_the_result_view_grid_20261025
**Source finding:** PERF-4 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** unmeasured — measure first.

## Phase 1: Measure

- [x] Time `set_result` offscreen with 50,000 synthetic rows across 8 columns; record the duration and the peak item count. — **23.6 s**, 450,002 tree items, 50,000 grid rows, 71.6 M hex characters (measured 2026-10-26 against `HEAD` in a worktree, see below).

## Phase 2: Change

- [x] Render the first N rows (500, not 2,000) with a `showing 2,000 of 50,000 — export for all rows` note, keep the export on the full payload, and leave the filter operating on the full record set rather than only the rendered page.

## Phase 3: Verify

- [x] Re-run the same 50,000-row fixture; record the after duration and row count beside the before numbers. — **0.33 s**, 4,503 tree items, 500 grid rows, 81 k hex characters, note reads `showing 500 of 50000 rows — export for all rows`.
- [x] Run the result-view GUI tests, then `ruff check`, `ruff format --check` and `ty check`. — `pytest tests/gui/test_result_view_payloads.py` 12 passed; ruff and format clean; `ty check kokertechdfs/ui/result_view.py` clean after the `isinstance(model, QStandardItemModel)` guard replaced the `hasattr` probe it flagged.

## Risks

- A cap that the filter also respects would hide matching rows behind a partial page: the filter must search all records, then render the first N matches, and the count in the note must follow the filter.

## Phase log (2026-10-25)

`kokertechdfs/ui/result_view.py` now renders at most `_GRID_ROW_CAP = 500` rows
and keeps the whole list in `_tabular_records`, which is the payload the export
writes; `grid_cap_note` (a real widget, `view.grid_cap_note`) reads
`showing <shown> of <total> rows — export for all rows` and is hidden when
nothing is truncated. `_on_filter_changed` searches every stored record through
`_record_matches` and re-renders the first page of the matches, so a hit beyond
the page is found and the note's count follows the filter. Cell text comes from
one helper, `_cell_text`, so the filter matches exactly what the grid shows.

Pinned by `tests/gui/test_result_view_payloads.py`:
`test_the_grid_is_capped_and_says_how_many_rows_it_hides`,
`test_a_short_result_shows_no_cap_note`,
`test_the_capped_grid_still_exports_every_row`,
`test_the_filter_searches_rows_beyond_the_rendered_page` and
`test_clear_removes_the_cap_note`. ## Measurement (2026-10-26)

Same fixture both sides: offscreen `QApplication`, one payload of 50,000 records
× 8 string columns, `ResultView.show_result` timed once per version. `HEAD`
(`b63f255`) was checked out as a worktree and imported through `PYTHONPATH`, so
the two runs differ only in this file.

| Quantity | before (`HEAD`) | after |
|---|---|---|
| `set_result` wall time | 23,583 ms | **334 ms** |
| grid rows rendered | 50,000 | **500** |
| tree items built | 450,002 | **4,503** |
| hex inspector characters | 71,648,801 | **80,951** |

The tree and hex panes were bounded in the same change because the grid cap
alone left a 23 s call: the tree built a `QStandardItem` per key and value, and
the hex dump rendered every byte of the payload.
