# Implementation Plan: Report a capped SQLite analysis as truncated

**Track:** sqlite_analysis_must_report_truncation_20261025
**Source finding:** REPO-5 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Add the failing test from the `Verify` line: a database with
      `max_tables + 5` tables currently reports `table_count == max_tables`
      with no truncation marker.

## Phase 2: Fix

- [x] Select `max_tables * 4 + 1` objects, or count `sqlite_master` separately,
      and add `truncated` plus a hidden count to the summary when the cap is hit.
- [x] Carry those fields through the surfaces that render the summary.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`,
      `ruff format --check` and `ty check`.

## Phase log (2026-10-26)

Landed: `analyze_sqlite` counts `sqlite_master` separately from the capped object
read and reports `truncated` plus `hidden_count` in `summary`, keeping
`table_count` and `object_count` as they were.

Pinned by `tests/unit/test_forensics_sqlite_analyzer.py`:
`test_a_capped_table_list_reports_truncated` (205 tables at `max_tables=200`
reports `truncated is True` and `hidden_count == 5`) and
`test_a_small_database_is_not_reported_as_truncated` (3 tables still report
`truncated is False`, `hidden_count == 0`, `table_count == 3`).

The surfaces were the half still missing: `dfs forensics sqlite` printed the
JSON payload and nothing else, so a human read the visible count as the total,
and the TUI panel answered `SQLite tables: 200`. Both now say
`showing 200 of 205` with the omitted count, and the case registration metadata
records `truncated`/`hidden_count` beside `table_count`. Pinned by
`test_the_cli_says_a_capped_table_list_is_truncated` and
`test_the_tui_message_says_a_capped_table_list_is_truncated`.

## Risks

- The summary shape is consumed by the CLI text rendering and the report; add
  the new keys without removing `table_count` or `object_count`.

Phase 3 run 2026-10-26: `pytest tests/unit/test_wallet_lookup.py tests/unit/test_ioc_db.py tests/unit/test_core_http.py tests/unit/test_forensics_sqlite_analyzer.py -q` -> 44 passed, exit 0; `pytest tests/unit tests/gui -q -p no:randomly` -> 1796 collected, 0 failed, 4 skipped, exit 0; `ruff check` clean, `ruff format --check` clean, `ty check` clean on `dfs/`, `dfs_headless_cli/` and `kokertechdfs/`.
