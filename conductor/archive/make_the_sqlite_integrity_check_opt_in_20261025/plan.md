# Implementation Plan: Make the SQLite deep check opt-in

**Track:** make_the_sqlite_integrity_check_opt_in_20261025
**Source finding:** PERF-5 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** unmeasured — measure first.

## Phase 1: Measure

- [x] Time `analyze_sqlite` on a 1 GB fixture with and without the pragma, and count the pages read by the default path. — no 1 GB database exists on this machine, so a seeded 48.5 MB one was used: 20 tables × 10,000 rows with `ANALYZE` run. Before: **246.4 ms**, 72 statements, row counts read by scanning every table. Pages read were not sampled; the statement count is the proxy.

## Phase 2: Change

- [x] Run `PRAGMA integrity_check` only behind a `--deep` flag and report `not run` otherwise; take row counts from `sqlite_stat1` when present, else mark them not computed instead of scanning every table.

## Phase 3: Verify

- [x] Re-time the same 1 GB fixture on the default path and on `--deep`; record both numbers beside the before numbers. — same 48.5 MB fixture: default **74.9 ms**, 71 statements, counts from `sqlite_stat1`, integrity `not run`; `deep=True, count_rows=True` **255.0 ms**, integrity `ok`, counts `counted`.
- [x] Run `tests/unit/test_forensics_sqlite_analyzer.py` and the report tests that render row counts, then `ruff check`, `ruff format --check` and `ty check`. — `test_forensics_sqlite_analyzer.py` and the reporting HTML tests pass; ruff, format and `ty` clean.

## Risks

- A report field that silently becomes `0` when the check was skipped would reproduce the "empty read as absence" defect; the skipped state must be spelled out and distinguishably rendered.

## Phase log (2026-10-25)

Changed: `dfs/modules/forensics/sqlite_analyzer.py` — `analyze_sqlite(path, *, max_tables=200,
sample_rows=3, count_rows=False, deep=False)`; per-table counts move to `_row_count`/`_stat1_row_count`
(`sqlite_stat1` first, else `None` with `row_count_source="not computed"`), and
`TableInfo.row_count_source` plus `SqliteAnalysis.integrity_check_status` carry where the numbers came
from. `PRAGMA integrity_check` runs only with `deep=True`, and `--deep` on `dfs forensics sqlite`
(`dfs_headless_cli/forensics.py`) turns on both the pragma and exact counts; the default branch prints
`Integrity check: not run (pass --deep)` above the JSON. The TUI panel and the interactive prompt keep
the default path, with a comment saying why.

Tests: `tests/unit/test_forensics_sqlite_analyzer.py` —
`test_the_default_analysis_runs_no_integrity_check_or_table_scan` (a guarded connection raises on the
pragma or a quoted `COUNT(*)`), `test_the_deep_check_still_reports_what_it_did`,
`test_row_counts_come_from_sqlite_stat1_when_it_has_them`,
`test_the_cli_reports_the_check_it_did_not_run`, `test_the_deep_flag_reaches_the_analyzer`. Three
existing assertions moved from `row_count` to `row_count_source` / `count_rows=True` because they were
asserting the scan this track removes.

## Measurement (2026-10-26)

A 1 GB fixture was not available, so the numbers come from a 48.5 MB seeded
database (20 tables × 10,000 rows of 200-byte text, `ANALYZE` run so
`sqlite_stat1` exists). `HEAD` (`b63f255`) was imported from a worktree for the
before column; statements were counted by wrapping the connection.

| Quantity | before (`HEAD`) | after (default) | after (`--deep`) |
|---|---|---|---|
| wall time | 246.4 ms | **74.9 ms** | 255.0 ms |
| statements | 72 | **71** | 15 + one `COUNT(*)` per table |
| integrity check | ran silently | **not run** | `ok` |
| row counts from | full scan | **`sqlite_stat1`** | counted |

The statement count barely moves because the scan is one `COUNT(*)` per table
either way; what the default path stops doing is reading every page for the
integrity pragma and the count scan, which is why the wall time falls 3.3× on a
48 MB file and would scale with the file rather than with the table count.The `--deep` path costs what the old default cost, on the same fixture — which
is the point of the track: the expensive read is now something the examiner asks
for, not something every analysis pays.
