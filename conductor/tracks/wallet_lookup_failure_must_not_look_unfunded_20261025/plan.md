# Implementation Plan: Stop reporting a failed wallet lookup as an address with no funds

**Track:** wallet_lookup_failure_must_not_look_unfunded_20261025
**Source finding:** REPO-1 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write the failing test named in the finding's `Verify` line and confirm it
      fails for the stated reason: the raising path returns a lookup with
      `balance=None` and no failure marker.

## Phase 2: Fix

- [x] Add `status` (ok / empty / failed) and an `error` field to
      `WalletLookup`, fill them in both handlers, and give
      `list_wallet_transactions` a result object instead of a bare list.
- [x] Update every caller that renders or serialises the lookup so the failed
      state reaches the report, rather than being folded into the empty one.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`,
      `ruff format --check` and `ty check`.

## Risks

- Callers that unpack the current dict or iterate the transaction list must keep
  working; keep `address` and `kind` unchanged so the display path is not
  rewritten in the same change.

## Phase log (2026-10-26)

`WalletLookup` carries `status` (`ok` / `empty` / `failed`) and `error`;
`lookup_wallet_address` fills them on the answered, empty and raising paths and
logs a failed read instead of only returning `balance=None`. An unsupported kind
is `failed` with the reason, not a zero balance. `list_wallet_transactions`
returns `WalletTransactions` — a `list` subclass that keeps the TUI payload a
JSON list while carrying `status`/`error` — so an empty answer and a failed
request are no longer the same `[]`. `enrich_wallet_addresses` serialises the
new fields through `dataclasses.asdict`, and the TUI call site
(`dfs_headless_cli/_tui_callback_crypto.py`, `crypto.transactions`) already
returns `_err` for `status == "failed"` and a distinct "no transactions"
message for the empty case.

Pinned by `tests/unit/test_wallet_lookup.py`:
`test_a_failed_lookup_is_not_reported_as_an_unfunded_address`,
`test_an_address_the_provider_does_not_know_is_empty`,
`test_a_failed_transaction_lookup_keeps_the_error`,
`test_an_address_with_no_transactions_is_empty`,
`test_an_unsupported_kind_is_a_failure_not_a_zero_balance` and
`test_transactions_are_still_a_plain_json_list`. Phase 3 is the coordinator's
run.

Phase 3 run 2026-10-26: `pytest tests/unit/test_wallet_lookup.py tests/unit/test_ioc_db.py tests/unit/test_core_http.py tests/unit/test_forensics_sqlite_analyzer.py -q` -> 44 passed, exit 0; `pytest tests/unit tests/gui -q -p no:randomly` -> 1796 collected, 0 failed, 4 skipped, exit 0; `ruff check` clean, `ruff format --check` clean, `ty check` clean on `dfs/`, `dfs_headless_cli/` and `kokertechdfs/`.
