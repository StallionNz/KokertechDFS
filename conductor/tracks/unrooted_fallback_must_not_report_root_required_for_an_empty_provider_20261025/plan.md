# Implementation Plan: Stop asserting a root requirement when the provider query merely found nothing

**Track:** unrooted_fallback_must_not_report_root_required_for_an_empty_provider_20261025
**Source finding:** REPO-2 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Add the failing test from the `Verify` line: a provider stub that returns
      no rows must not raise, and the current code raises `DeviceError`.

## Phase 2: Fix

- [ ] Give `provider_query` an outcome (rows plus a `failed` flag, or a raised
      read error) and keep "no rows" as a successful empty result.
- [ ] Update the SMS, call-log and contacts callers to raise only on the failed
      outcome, naming the provider they could not read.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`,
      `ruff format --check` and `ty check`.

## Risks

- The direct-database fallback depends on the current raise to trigger a second
  path; check that a failed provider still reaches that fallback while an empty
  one does not.
