# Implementation Plan: Make the result filter filter what the view actually shows

**Track:** result_filter_does_not_filter_the_tree_20261025
**Source finding:** UI-5 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write the failing GUI test named in the finding's `Verify` line and confirm it fails for the stated reason.

## Phase 2: Change

- [x] Filter the tree model too (hide items whose row text does not match, keeping matched parents visible), or state that the filter covers the table and switch views when the user types.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; GUI tests need `QT_QPA_PLATFORM=offscreen`.

## Risks

- Hiding a tree row whose descendant matches removes the match from view; the filter must keep ancestors visible.

## Phase log (2026-10-26)

Landed in `9fb585d` and never ticked. `ResultView._filter_tree_rows` hides rows whose own cells and children do not match and keeps a parent visible when the only match is beneath it; the grid still filters in place for a short result, and searches every stored record once PERF-4 capped the rendered page.

Pinned by `tests/gui/test_result_view_payloads.py`: `test_the_filter_hides_tree_rows_without_a_match` (and, for the capped path, `test_the_filter_searches_rows_beyond_the_rendered_page`).
