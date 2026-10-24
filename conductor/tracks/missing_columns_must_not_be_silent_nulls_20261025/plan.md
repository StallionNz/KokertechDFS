# Implementation Plan: Report a missing column instead of silently selecting NULL for it

**Track:** missing_columns_must_not_be_silent_nulls_20261025
**Source finding:** REPO-4 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Add the failing test from the `Verify` line: a table without the date
      column currently returns rows with `date_ms=None` instead of reporting the
      projection gap.

## Phase 2: Fix

- [ ] Make each fallback query report the columns it actually selected (a
      projection field on the result) instead of substituting `NULL`.
- [ ] Carry that projection into the extraction result so a missing column is
      visible, and keep the original ordering guarantee in every step.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`,
      `ruff format --check` and `ty check`.

## Risks

- Five parsers share the ladder; a fix in one leaves the others reporting
  undated rows. Apply the same contract to all five, or extract it once.
