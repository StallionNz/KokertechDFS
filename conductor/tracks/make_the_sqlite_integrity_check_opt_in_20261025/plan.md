# Implementation Plan: Make the SQLite deep check opt-in

**Track:** make_the_sqlite_integrity_check_opt_in_20261025
**Source finding:** PERF-5 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** unmeasured — measure first.

## Phase 1: Measure

- [ ] Time `analyze_sqlite` on a 1 GB fixture with and without the pragma, and count the pages read by the default path.

## Phase 2: Change

- [ ] Run `PRAGMA integrity_check` only behind a `--deep` flag and report `not run` otherwise; take row counts from `sqlite_stat1` when present, else mark them not computed instead of scanning every table.

## Phase 3: Verify

- [ ] Re-time the same 1 GB fixture on the default path and on `--deep`; record both numbers beside the before numbers.
- [ ] Run `tests/unit/test_forensics_sqlite_analyzer.py` and the report tests that render row counts, then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- A report field that silently becomes `0` when the check was skipped would reproduce the "empty read as absence" defect; the skipped state must be spelled out and distinguishably rendered.
