import pathlib

from dfs.modules.crypto_wallet import wallet as wallet_mod


def test_extract_wallet_addresses_from_sqlite(tmp_path: pathlib.Path) -> None:
    sample = (
        "addr 0x52908400098527886E0F7030069857D2E4169EE7 and 1BoatSLRHtKNngkdXEeobR76b53LETtpyT"
    )
    p = tmp_path / "db.sqlite"
    p.write_text(sample, encoding="utf-8")
    out = wallet_mod.extract_wallet_addresses_from_sqlite(p, limit=10)
    kinds = {w.kind for w in out}
    assert {"eth", "btc"}.issubset(kinds)


def test_lookup_wallet_address_invalid_kind() -> None:
    out = wallet_mod.lookup_wallet_address("addr", "x")
    assert out.balance is None
    assert out.status == "failed"
    assert "unsupported kind" in (out.error or "")


def test_lookup_wallet_address_success(monkeypatch) -> None:
    monkeypatch.setattr(
        wallet_mod, "http_get_json", lambda *_a, **_k: {"final_balance": 1, "n_tx": 2}
    )
    out = wallet_mod.lookup_wallet_address("0x52908400098527886E0F7030069857D2E4169EE7", "eth")
    assert out.balance == 1
    assert out.tx_count == 2
    assert out.status == "ok"


def test_a_failed_wallet_lookup_is_not_an_unfunded_address(monkeypatch) -> None:
    """A timeout and a real zero balance used to be the same object."""

    def _boom(*_args, **_kwargs):
        raise OSError("connection refused")

    monkeypatch.setattr(wallet_mod, "http_get_json", _boom)

    out = wallet_mod.lookup_wallet_address("0x52908400098527886E0F7030069857D2E4169EE7", "eth")

    assert out.status == "failed"
    assert "connection refused" in (out.error or "")
    assert out.balance is None


def test_a_provider_answer_without_numbers_is_empty_not_zero(monkeypatch) -> None:
    monkeypatch.setattr(wallet_mod, "http_get_json", lambda *_a, **_k: {})

    out = wallet_mod.lookup_wallet_address("0x52908400098527886E0F7030069857D2E4169EE7", "eth")

    assert out.status == "empty"
    assert out.balance is None


def test_list_wallet_transactions(monkeypatch) -> None:
    monkeypatch.setattr(
        wallet_mod,
        "http_get_json",
        lambda *_a, **_k: {
            "txrefs": [{"tx_hash": "h", "value": 1, "confirmations": 2, "received": "r"}]
        },
    )
    out = wallet_mod.list_wallet_transactions("1BoatSLRHtKNngkdXEeobR76b53LETtpyT", "btc", limit=1)
    assert out[0]["hash"] == "h"
    assert out.status == "ok"


def test_a_failed_transaction_read_is_not_an_address_with_none(monkeypatch) -> None:
    """The empty list from the failure handler read as "no transactions"."""

    def _boom(*_args, **_kwargs):
        raise TimeoutError("slow provider")

    monkeypatch.setattr(wallet_mod, "http_get_json", _boom)

    out = wallet_mod.list_wallet_transactions("1BoatSLRHtKNngkdXEeobR76b53LETtpyT", "btc")

    assert out.status == "failed"
    assert "slow provider" in (out.error or "")
    assert out == []


def test_an_address_with_no_transactions_is_empty_not_failed(monkeypatch) -> None:
    monkeypatch.setattr(wallet_mod, "http_get_json", lambda *_a, **_k: {"txrefs": []})

    out = wallet_mod.list_wallet_transactions("1BoatSLRHtKNngkdXEeobR76b53LETtpyT", "btc")

    assert out.status == "empty"
    assert out == []


def test_extract_wallet_addresses_multi_chain(tmp_path: pathlib.Path) -> None:
    sample = """
    ETH: 0x52908400098527886E0F7030069857D2E4169EE7
    BTC Legacy: 1BoatSLRHtKNngkdXEeobR76b53LETtpyT
    BTC SegWit: bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq
    Solana: 11111111111111111111111111111111
    Tron: TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t
    Doge: DH5yaieqoZN36fDVciNyRueRGvGLR3mr7L
    LTC Bech32: ltc1qg424um7urdfpjp5wfcmep55t9sw999863s630q
    """
    p = tmp_path / "multi_chain.txt"
    p.write_text(sample, encoding="utf-8")
    out = wallet_mod.extract_wallet_addresses_from_sqlite(p, limit=20)
    kinds = {w.kind for w in out}
    assert {"eth", "btc", "sol", "trx", "doge", "ltc"}.issubset(kinds)


def test_detect_bip39_phrases() -> None:
    text_valid = (
        "Secret words: 1. abandon 2. abandon 3. abandon 4. abandon 5. abandon 6. abandon "
        "7. abandon 8. abandon 9. abandon 10. abandon 11. abandon 12. about - keep safe!"
    )
    matches = wallet_mod.detect_bip39_phrases(text_valid, source="notes.txt")
    assert len(matches) == 1
    assert matches[0].word_count == 12
    assert matches[0].valid_checksum is True
    assert matches[0].source == "notes.txt"

    text_invalid_checksum = (
        "abandon ability able about above absent absorb abstract absurd abuse access accident"
    )
    matches_inv = wallet_mod.detect_bip39_phrases(text_invalid_checksum, source="bad.txt")
    assert len(matches_inv) == 1
    assert matches_inv[0].word_count == 12
    assert matches_inv[0].valid_checksum is False


def test_detect_web3_keystores() -> None:
    raw_keystore = """
    Random logs before
    {"address":"008aeeda4d805471df9b2a5b0f38a0c3bcba786b","crypto":{"cipher":"aes-128-ctr","ciphertext":"d1727e","kdf":"scrypt","mac":"517075"},"id":"3198bc9c","version":3}
    Random logs after
    """
    matches = wallet_mod.detect_web3_keystores(raw_keystore, source="wallet_log.txt")
    assert len(matches) == 1
    km = matches[0]
    assert km.address == "008aeeda4d805471df9b2a5b0f38a0c3bcba786b"
    assert km.kdf == "scrypt"
    assert km.cipher == "aes-128-ctr"
    assert km.version == 3


def test_scan_file_for_crypto_artifacts(tmp_path: pathlib.Path) -> None:
    content = (
        "Wallet: 0x52908400098527886E0F7030069857D2E4169EE7\n"
        "Seed: abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about\n"
    )
    f = tmp_path / "crypto_evidence.txt"
    f.write_text(content, encoding="utf-8")
    report = wallet_mod.scan_file_for_crypto_artifacts(f)
    assert len(report["addresses"]) >= 1
    assert len(report["mnemonics"]) >= 1
    assert report["source"] == str(f)
