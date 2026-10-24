from __future__ import annotations

import dataclasses
import hashlib
import json
import pathlib
import re
from collections.abc import Iterable
from typing import Any

from dfs.core.acquisition import AcquisitionLog
from dfs.core.http import http_get_json
from dfs.core.logging import get_logger
from dfs.modules.crypto_wallet._bip39_words import (
    BIP39_WORD_TO_INDEX,
    BIP39_WORDSET,
)

log = get_logger()

__all__ = [
    "Bip39MnemonicMatch",
    "WalletAddress",
    "WalletLookup",
    "WalletTransactions",
    "Web3KeystoreMatch",
    "detect_bip39_phrases",
    "detect_web3_keystores",
    "enrich_wallet_addresses",
    "extract_wallet_addresses_from_sqlite",
    "list_wallet_transactions",
    "lookup_wallet_address",
    "scan_file_for_crypto_artifacts",
    "verify_bip39_checksum",
]


@dataclasses.dataclass(frozen=True)
class WalletAddress:
    address: str
    kind: str
    source: str


@dataclasses.dataclass(frozen=True)
class WalletLookup:
    address: str
    kind: str
    balance: int | None
    tx_count: int | None
    raw: dict[str, Any]
    #: ``ok`` (the provider answered with data), ``empty`` (it answered with
    #: nothing) or ``failed`` (the request raised, or the kind is unsupported).
    #: Without a status a timeout and a genuine zero balance are one object.
    status: str = "unknown"
    error: str | None = None


class WalletTransactions(list[dict[str, Any]]):
    """Transactions for one address, plus how the read went.

    A ``list`` subclass rather than a wrapper because the TUI result payload is
    a JSON list and its callers iterate it directly. ``status`` is what a bare
    list could not carry: an empty result from a failed request and an address
    with no transactions are the same ``[]``.
    """

    status: str
    error: str | None

    def __init__(
        self,
        transactions: Iterable[dict[str, Any]] = (),
        *,
        status: str = "ok",
        error: str | None = None,
    ) -> None:
        super().__init__(transactions)
        self.status = status
        self.error = error


@dataclasses.dataclass(frozen=True)
class Bip39MnemonicMatch:
    phrase: str
    word_count: int
    valid_checksum: bool
    source: str


@dataclasses.dataclass(frozen=True)
class Web3KeystoreMatch:
    address: str | None
    version: int | None
    kdf: str | None
    cipher: str | None
    source: str
    raw_json: dict[str, Any]


# Base58 alphabet & mapping
_B58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_B58_MAP = {c: i for i, c in enumerate(_B58_ALPHABET)}

# Regex patterns for various cryptocurrencies
_RE_ETH = re.compile(r"\b0x[a-fA-F0-9]{40}\b")
_RE_BTC_LEGACY = re.compile(r"\b[13][a-km-zA-HJ-NP-Z1-9]{25,34}\b")
_RE_BTC_BECH32 = re.compile(r"\bbc1[ac-hj-np-z02-9]{25,90}\b", re.IGNORECASE)
_RE_SOLANA = re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b")
_RE_TRON = re.compile(r"\bT[1-9A-HJ-NP-Za-km-z]{33}\b")
_RE_LTC_LEGACY = re.compile(r"\b[LM3][a-km-zA-HJ-NP-Z1-9]{26,33}\b")
_RE_LTC_BECH32 = re.compile(r"\bltc1[ac-hj-np-z02-9]{25,90}\b", re.IGNORECASE)
_RE_DOGE = re.compile(r"\bD[5-9A-HJ-NP-U][1-9A-HJ-NP-Za-km-z]{32}\b")


def _b58decode(s: str) -> bytes | None:
    val = 0
    for c in s:
        if c not in _B58_MAP:
            return None
        val = val * 58 + _B58_MAP[c]
    out = bytearray()
    while val > 0:
        val, mod = divmod(val, 256)
        out.append(mod)
    out.reverse()
    pad = 0
    for c in s:
        if c == "1":
            pad += 1
        else:
            break
    return bytes(pad) + bytes(out)


def _verify_b58check(s: str, valid_prefixes: tuple[int, ...] | None = None) -> bool:
    raw = _b58decode(s)
    if not raw or len(raw) < 5:
        return False
    if valid_prefixes is not None and raw[0] not in valid_prefixes:
        return False
    payload = raw[:-4]
    checksum = raw[-4:]
    digest = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    return checksum == digest


def verify_bip39_checksum(words: list[str]) -> bool:
    if len(words) not in {12, 15, 18, 21, 24}:
        return False
    bit_str_parts: list[str] = []
    for w in words:
        idx = BIP39_WORD_TO_INDEX.get(w)
        if idx is None:
            return False
        bit_str_parts.append(f"{idx:011b}")
    bit_str = "".join(bit_str_parts)

    n = len(words)
    total_bits = n * 11
    cs_len = total_bits // 33
    ent_len = total_bits - cs_len
    ent_bits = bit_str[:ent_len]
    cs_bits = bit_str[ent_len:]

    ent_bytes = bytearray()
    for i in range(0, ent_len, 8):
        ent_bytes.append(int(ent_bits[i : i + 8], 2))

    h = hashlib.sha256(ent_bytes).digest()
    h_bits = f"{h[0]:08b}"
    return h_bits[:cs_len] == cs_bits


#: Wallet artifacts are device dumps. A ``Web Data`` or wallet file read whole can
#: be hundreds of megabytes, and this file used to be read twice in one scan.
_WALLET_READ_MAX_MB = 256


def _read_text_capped(
    path: pathlib.Path, max_mb: int = _WALLET_READ_MAX_MB
) -> tuple[str, OSError | ValueError | None]:
    """Return *path* decoded as UTF-8, or ``""`` and why it could not be read.

    The read is bounded so a multi-gigabyte artifact is not materialised just to
    run regexes over it. The failure is returned rather than raised, so a caller
    can record it instead of reporting an empty file.
    """
    max_bytes = max_mb * 1024 * 1024
    try:
        size = path.stat().st_size
        if size > max_bytes:
            raise ValueError(f"{path} is {size} bytes, over the {max_mb} MB read ceiling")
        return path.read_bytes().decode("utf-8", errors="ignore"), None
    except (OSError, ValueError) as exc:
        return "", exc


def _extract_addresses(text: str, source: str, limit: int = 5000) -> list[WalletAddress]:
    """Return the wallet addresses in already-read *text*."""
    out: dict[str, WalletAddress] = {}

    # 1. Ethereum / EVM
    for m in _RE_ETH.finditer(text):
        addr = m.group(0)
        out[addr] = WalletAddress(address=addr, kind="eth", source=source)
        if len(out) >= limit:
            return list(out.values())

    # 2. Bitcoin Bech32 (SegWit / Taproot)
    for m in _RE_BTC_BECH32.finditer(text):
        addr = m.group(0)
        out[addr] = WalletAddress(address=addr, kind="btc", source=source)
        if len(out) >= limit:
            return list(out.values())

    # 3. Bitcoin Legacy / P2SH
    for m in _RE_BTC_LEGACY.finditer(text):
        addr = m.group(0)
        if _verify_b58check(addr, (0x00, 0x05)):
            out[addr] = WalletAddress(address=addr, kind="btc", source=source)
            if len(out) >= limit:
                return list(out.values())

    # 4. Tron Base58Check (prefix 0x41)
    for m in _RE_TRON.finditer(text):
        addr = m.group(0)
        if _verify_b58check(addr, (0x41,)):
            out[addr] = WalletAddress(address=addr, kind="trx", source=source)
            if len(out) >= limit:
                return list(out.values())

    # 5. Dogecoin Base58Check (prefix 0x1E)
    for m in _RE_DOGE.finditer(text):
        addr = m.group(0)
        if _verify_b58check(addr, (0x1E,)):
            out[addr] = WalletAddress(address=addr, kind="doge", source=source)
            if len(out) >= limit:
                return list(out.values())

    # 6. Litecoin Bech32
    for m in _RE_LTC_BECH32.finditer(text):
        addr = m.group(0)
        out[addr] = WalletAddress(address=addr, kind="ltc", source=source)
        if len(out) >= limit:
            return list(out.values())

    # 7. Litecoin Legacy
    for m in _RE_LTC_LEGACY.finditer(text):
        addr = m.group(0)
        if _verify_b58check(addr, (0x30, 0x32)):
            out[addr] = WalletAddress(address=addr, kind="ltc", source=source)
            if len(out) >= limit:
                return list(out.values())

    # 8. Solana Base58 Ed25519 (exact 32 bytes decoded)
    for m in _RE_SOLANA.finditer(text):
        addr = m.group(0)
        if addr in out:
            continue
        raw_b58 = _b58decode(addr)
        if raw_b58 is not None and len(raw_b58) == 32:
            out[addr] = WalletAddress(address=addr, kind="sol", source=source)
            if len(out) >= limit:
                return list(out.values())

    return list(out.values())


def extract_wallet_addresses_from_sqlite(
    path: pathlib.Path, limit: int = 5000
) -> list[WalletAddress]:
    """Read *path* once, bounded, and return the wallet addresses it contains."""
    text, _error = _read_text_capped(path)
    if not text:
        return []
    return _extract_addresses(text, str(path), limit)


def detect_bip39_phrases(text: str, source: str = "") -> list[Bip39MnemonicMatch]:
    cleaned = re.sub(r"[^a-zA-Z]+", " ", text).lower()
    tokens = cleaned.split()
    results: list[Bip39MnemonicMatch] = []
    seen: set[str] = set()

    i = 0
    while i < len(tokens):
        if tokens[i] in BIP39_WORDSET:
            start = i
            while i < len(tokens) and tokens[i] in BIP39_WORDSET:
                i += 1
            run = tokens[start:i]

            matched = False
            for target_len in (24, 21, 18, 15, 12):
                if len(run) >= target_len:
                    for offset in range(len(run) - target_len + 1):
                        sub = run[offset : offset + target_len]
                        if verify_bip39_checksum(sub):
                            phrase = " ".join(sub)
                            if phrase not in seen:
                                seen.add(phrase)
                                results.append(
                                    Bip39MnemonicMatch(
                                        phrase=phrase,
                                        word_count=target_len,
                                        valid_checksum=True,
                                        source=source,
                                    )
                                )
                            matched = True
            if not matched and len(run) in {12, 15, 18, 21, 24}:
                phrase = " ".join(run)
                if phrase not in seen:
                    seen.add(phrase)
                    results.append(
                        Bip39MnemonicMatch(
                            phrase=phrase,
                            word_count=len(run),
                            valid_checksum=False,
                            source=source,
                        )
                    )
        else:
            i += 1

    return results


def _check_keystore_dict(d: dict[str, Any], source: str) -> Web3KeystoreMatch | None:
    if not isinstance(d, dict):
        return None
    crypto = d.get("crypto") or d.get("Crypto")
    if not isinstance(crypto, dict):
        return None

    kdf = crypto.get("kdf")
    cipher = crypto.get("cipher")
    address = d.get("address")
    version = d.get("version")

    if kdf or cipher or "ciphertext" in crypto:
        v_int: int | None = None
        if isinstance(version, int):
            v_int = version
        elif isinstance(version, str) and version.isdigit():
            v_int = int(version)
        return Web3KeystoreMatch(
            address=str(address) if address is not None else None,
            version=v_int,
            kdf=str(kdf) if kdf is not None else None,
            cipher=str(cipher) if cipher is not None else None,
            source=source,
            raw_json=d,
        )
    return None


def detect_web3_keystores(
    text_or_json: str, source: str = "", *, log: AcquisitionLog | None = None
) -> list[Web3KeystoreMatch]:
    matches: list[Web3KeystoreMatch] = []
    # Fast path: entire text is valid JSON
    try:
        obj = json.loads(text_or_json)
        if isinstance(obj, dict):
            km = _check_keystore_dict(obj, source)
            if km:
                return [km]
        elif isinstance(obj, list):
            for item in obj:
                if isinstance(item, dict):
                    km = _check_keystore_dict(item, source)
                    if km:
                        matches.append(km)
            if matches:
                return matches
    except Exception as exc:
        # Only a *JSON-shaped* input that fails to parse is a failure worth
        # recording. Text that is not JSON at all lands here too, by design —
        # that is the signal to fall through to the regex scan below, and
        # reporting it would turn every plain-text file into a false alarm.
        if log is not None and text_or_json.lstrip()[:1] in {"{", "["}:
            log.record(source=source or "<text>", operation="parse keystore JSON", error=exc)

    # Search for embedded JSON keystore structures
    seen_addresses: set[str | None] = set()
    for m in re.finditer(r'"(?:crypto|Crypto)"', text_or_json):
        start_idx = m.start()
        brace_count = 0
        open_pos = -1
        for i in range(start_idx, -1, -1):
            if text_or_json[i] == "}":
                brace_count += 1
            elif text_or_json[i] == "{":
                if brace_count == 0:
                    open_pos = i
                    break
                else:
                    brace_count -= 1
        if open_pos == -1:
            continue

        depth = 0
        in_str = False
        esc = False
        close_pos = -1
        for i in range(open_pos, len(text_or_json)):
            c = text_or_json[i]
            if esc:
                esc = False
                continue
            if c == "\\":
                esc = True
                continue
            if c == '"':
                in_str = not in_str
                continue
            if not in_str:
                if c == "{":
                    depth += 1
                elif c == "}":
                    depth -= 1
                    if depth == 0:
                        close_pos = i
                        break
        if close_pos != -1:
            snippet = text_or_json[open_pos : close_pos + 1]
            try:
                d = json.loads(snippet)
                if isinstance(d, dict):
                    km = _check_keystore_dict(d, source)
                    if km and km.address not in seen_addresses:
                        seen_addresses.add(km.address)
                        matches.append(km)
            except Exception:  # noqa: S110 — a malformed candidate is skipped by design
                # Deliberately swallow-by-design, not an acquisition failure: the
                # candidate was a heuristic brace match inside text that was read
                # successfully, and the text has already been through the entropy
                # and mnemonic scans by this point. Nothing was left unread.
                continue

    return matches


def scan_file_for_crypto_artifacts(path: pathlib.Path) -> dict[str, Any]:
    acquisitions = AcquisitionLog(subject="crypto_wallet_scan")
    text, read_error = _read_text_capped(path)
    if read_error is not None:
        # Was `except Exception: text = ""`, which made an unreadable file
        # indistinguishable from an empty one. A file over the read ceiling is
        # recorded here for the same reason: it was not read.
        acquisitions.record(source=str(path), operation="read artifact", error=read_error)

    src = str(path)
    addresses = _extract_addresses(text, src)
    mnemonics = detect_bip39_phrases(text, source=src)
    keystores = detect_web3_keystores(text, source=src, log=acquisitions)

    return {
        "source": src,
        "status": acquisitions.status(found=bool(addresses or mnemonics or keystores)).value,
        "acquisition_errors": acquisitions.as_dicts(),
        "addresses": [dataclasses.asdict(a) for a in addresses],
        "mnemonics": [dataclasses.asdict(m) for m in mnemonics],
        "keystores": [dataclasses.asdict(k) for k in keystores],
    }


def lookup_wallet_address(address: str, kind: str) -> WalletLookup:
    a = address.strip()
    k = kind.lower().strip()
    if k not in {"btc", "eth", "ltc", "doge"}:
        return WalletLookup(
            address=a,
            kind=k,
            balance=None,
            tx_count=None,
            raw={},
            status="failed",
            error=f"unsupported kind {k!r}",
        )
    try:
        url = f"https://api.blockcypher.com/v1/{k}/main/addrs/{a}/balance"
        raw = http_get_json(
            url, timeout_s=20.0, max_attempts=4, cache_ttl_s=10 * 60, rate_limit_per_s=1.0
        )
        payload = raw if isinstance(raw, dict) else {}
        balance = payload.get("final_balance")
        tx_count = payload.get("n_tx")
        # A provider answer that carries neither number is not a balance of
        # zero: say so, so a report cannot present it as an unfunded address.
        status = "ok" if (balance is not None or tx_count is not None) else "empty"
        return WalletLookup(
            address=a,
            kind=k,
            balance=int(balance) if balance is not None else None,
            tx_count=int(tx_count) if tx_count is not None else None,
            raw=raw if isinstance(raw, dict) else {"raw": raw},
            status=status,
        )
    except Exception as exc:  # noqa: BLE001 — any transport or parse error is a failed read
        log.warning("wallet_lookup_failed", exc_info=True, kind=k, address=a)
        return WalletLookup(
            address=a,
            kind=k,
            balance=None,
            tx_count=None,
            raw={},
            status="failed",
            error=f"{type(exc).__name__}: {exc}",
        )


def enrich_wallet_addresses(addrs: list[WalletAddress]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for w in addrs:
        lk = lookup_wallet_address(w.address, w.kind)
        out.append(
            {
                "address": w.address,
                "kind": w.kind,
                "source": w.source,
                "lookup": dataclasses.asdict(lk),
            }
        )
    return out


def list_wallet_transactions(address: str, kind: str, *, limit: int = 50) -> WalletTransactions:
    a = address.strip()
    k = kind.lower().strip()
    if k not in {"btc", "eth", "ltc", "doge"}:
        return WalletTransactions(status="failed", error=f"unsupported kind {k!r}")
    try:
        url = f"https://api.blockcypher.com/v1/{k}/main/addrs/{a}"
        raw = http_get_json(
            url, timeout_s=20.0, max_attempts=4, cache_ttl_s=10 * 60, rate_limit_per_s=1.0
        )
        txrefs = raw.get("txrefs") if isinstance(raw, dict) else None
        if not isinstance(txrefs, list):
            return WalletTransactions(status="failed", error="response carried no txrefs list")
        out = WalletTransactions()
        for tx in txrefs[: max(1, int(limit))]:
            if not isinstance(tx, dict):
                continue
            out.append(
                {
                    "hash": tx.get("tx_hash"),
                    "value": tx.get("value"),
                    "confirmations": tx.get("confirmations"),
                    "received": tx.get("received"),
                    "double_spend": tx.get("double_spend"),
                }
            )
        out.status = "ok" if out else "empty"
        return out
    except Exception as exc:  # noqa: BLE001 — any transport or parse error is a failed read
        log.warning("wallet_transactions_failed", exc_info=True, kind=k, address=a)
        return WalletTransactions(status="failed", error=f"{type(exc).__name__}: {exc}")
