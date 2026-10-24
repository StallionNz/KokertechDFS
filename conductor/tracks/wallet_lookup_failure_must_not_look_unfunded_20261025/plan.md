# Implementation Plan: Stop reporting a failed wallet lookup as an address with no funds

**Track:** wallet_lookup_failure_must_not_look_unfunded_20261025
**Source finding:** REPO-1 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing test named in the finding's `Verify` line and confirm it
      fails for the stated reason: the raising path returns a lookup with
      `balance=None` and no failure marker.

## Phase 2: Fix

- [ ] Add `status` (ok / empty / failed) and an `error` field to
      `WalletLookup`, fill them in both handlers, and give
      `list_wallet_transactions` a result object instead of a bare list.
- [ ] Update every caller that renders or serialises the lookup so the failed
      state reaches the report, rather than being folded into the empty one.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`,
      `ruff format --check` and `ty check`.

## Risks

- Callers that unpack the current dict or iterate the transaction list must keep
  working; keep `address` and `kind` unchanged so the display path is not
  rewritten in the same change.
