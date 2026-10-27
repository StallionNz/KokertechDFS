# Feature Specification: Stop reporting a failed wallet lookup as an address with no funds

## Overview

`dfs/modules/crypto_wallet/wallet.py:458-460` catches every exception from the
lookup and returns `WalletLookup(address=a, kind=k, balance=None, tx_count=None,
raw={})`; the transactions path at `dfs/modules/crypto_wallet/wallet.py:505-507`
returns `[]` from the same handler. `WalletLookup` carries only
address/kind/balance/tx_count/raw, so a timeout, a rate-limit response and a
genuine zero-balance answer produce the same object. The report then presents a
read that failed exactly as it presents an address that holds nothing — the
failed-versus-empty confusion this product exists to avoid.

## Goals

- A lookup that could not be completed is reported as failed, with the error
  kept, and is never rendered as an address with no funds.
- A lookup that completed and found nothing stays distinguishable from both.

## Scope

**In:** `dfs/modules/crypto_wallet/wallet.py` (the lookup and transaction
paths), the value type they return, and every caller that renders or serialises
it.
**Out:** which provider is used, the per-address rate limit, and the shape of
the on-disk wallet parsing.

## Acceptance criteria

- [ ] `pytest tests/unit/test_wallet_lookup.py -k 'failure'` passes: an HTTP
      call that raises yields `status == "failed"` and retains the error.
- [ ] An address the provider genuinely does not know yields `status == "empty"`
      and is rendered differently from the failed case.
- [ ] The wrong outcome is no longer produced: no report line shows an
      unreadable address as one with a zero balance and no history.
