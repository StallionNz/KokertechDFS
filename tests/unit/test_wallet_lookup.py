"""A lookup that could not be completed is not an unfunded address.

``WalletLookup`` used to carry only address/kind/balance/tx_count/raw, and both
the balance and the transaction path swallowed every exception. A timeout, a
rate-limit response and a genuine zero-balance answer were therefore the same
object, and a report could present a read that failed as an address holding
nothing — the failed-versus-empty confusion this product exists to avoid.
"""

import pytest

from dfs.modules.crypto_wallet.wallet import (
    WalletAddress,
    enrich_wallet_addresses,
    list_wallet_transactions,
    lookup_wallet_address,
)


def test_enrich_wallet_addresses_lookup(monkeypatch) -> None:
    from dfs.modules.crypto_wallet import wallet

    monkeypatch.setattr(
        wallet, "http_get_json", lambda url, **kwargs: {"final_balance": 123, "n_tx": 4}
    )
    rows = enrich_wallet_addresses([WalletAddress(address="1abc", kind="btc", source="t")])
    assert rows[0]["lookup"]["balance"] == 123


def test_a_failed_lookup_is_not_reported_as_an_unfunded_address(monkeypatch) -> None:
    """A raising transport yields ``failed`` and keeps the reason (REPO-1)."""
    from dfs.modules.crypto_wallet import wallet

    def refuse(url, **kwargs):
        raise TimeoutError("provider did not answer")

    monkeypatch.setattr(wallet, "http_get_json", refuse)

    result = lookup_wallet_address("1abc", "btc")

    assert result.status == "failed"
    assert result.balance is None
    assert result.error is not None
    assert "TimeoutError" in result.error
    assert "provider did not answer" in result.error


def test_an_address_the_provider_does_not_know_is_empty(monkeypatch) -> None:
    """An answer carrying no numbers is ``empty``, not a balance of zero."""
    from dfs.modules.crypto_wallet import wallet

    monkeypatch.setattr(wallet, "http_get_json", lambda url, **kwargs: {})

    result = lookup_wallet_address("1abc", "btc")

    assert result.status == "empty"
    assert result.error is None
    assert result.balance is None


def test_a_successful_lookup_is_ok(monkeypatch) -> None:
    from dfs.modules.crypto_wallet import wallet

    monkeypatch.setattr(
        wallet, "http_get_json", lambda url, **kwargs: {"final_balance": 0, "n_tx": 0}
    )

    result = lookup_wallet_address("1abc", "btc")

    assert result.status == "ok"
    assert result.balance == 0
    assert result.tx_count == 0


@pytest.mark.parametrize("kind", ["xmr", ""])
def test_an_unsupported_kind_is_a_failure_not_a_zero_balance(kind: str) -> None:
    result = lookup_wallet_address("1abc", kind)

    assert result.status == "failed"
    assert result.error


def test_a_failed_transaction_lookup_keeps_the_error(monkeypatch) -> None:
    """``[]`` from a failed request must not read as an address with no history."""
    from dfs.modules.crypto_wallet import wallet

    def refuse(url, **kwargs):
        raise ConnectionError("rate limited")

    monkeypatch.setattr(wallet, "http_get_json", refuse)

    result = list_wallet_transactions("1abc", "btc")

    assert result.status == "failed"
    assert result.error is not None
    assert "ConnectionError" in result.error


def test_an_address_with_no_transactions_is_empty(monkeypatch) -> None:
    from dfs.modules.crypto_wallet import wallet

    monkeypatch.setattr(wallet, "http_get_json", lambda url, **kwargs: {"txrefs": []})

    result = list_wallet_transactions("1abc", "btc")

    assert result.status == "empty"
    assert result.error is None
    assert list(result) == []


def test_transactions_are_still_a_plain_json_list(monkeypatch) -> None:
    """The TUI payload is a JSON list; the status rides along, it does not wrap."""
    from dfs.modules.crypto_wallet import wallet

    monkeypatch.setattr(
        wallet,
        "http_get_json",
        lambda url, **kwargs: {"txrefs": [{"tx_hash": "aa", "value": 5, "confirmations": 2}]},
    )

    result = list_wallet_transactions("1abc", "btc")

    assert result.status == "ok"
    assert isinstance(result, list)
    assert result[0]["hash"] == "aa"
