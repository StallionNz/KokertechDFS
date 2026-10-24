# Implementation Plan: Report a capped SQLite analysis as truncated

**Track:** sqlite_analysis_must_report_truncation_20261025
**Source finding:** REPO-5 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Add the failing test from the `Verify` line: a database with
      `max_tables + 5` tables currently reports `table_count == max_tables`
      with no truncation marker.

## Phase 2: Fix

- [ ] Select `max_tables * 4 + 1` objects, or count `sqlite_master` separately,
      and add `truncated` plus a hidden count to the summary when the cap is hit.
- [ ] Carry those fields through the surfaces that render the summary.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`,
      `ruff format --check` and `ty check`.

## Risks

- The summary shape is consumed by the CLI text rendering and the report; add
  the new keys without removing `table_count` or `object_count`.
