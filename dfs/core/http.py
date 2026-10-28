from __future__ import annotations

import base64
import collections
import contextlib
import hashlib
import http.client
import json
import math
import os
import pathlib
import random
import ssl
import threading
import time
from typing import Any
from urllib.parse import urlparse

from dfs.core.exceptions import DfsError
from dfs.core.execution_policy import ExecutionGateway, ExecutionIntent
from dfs.core.logging import get_logger


class HttpError(DfsError):
    pass


log = get_logger()
_rate_lock = threading.Lock()
_rate_last_call: dict[str, float] = {}

# In-memory cache layer: avoids repeated disk reads, JSON decode, and
# decryption for hot URLs.  Entries are stored as raw bytes keyed by the
# same SHA-256 hash used for the on-disk files.
_mem_cache_lock = threading.Lock()
_mem_cache: collections.OrderedDict[str, tuple[bytes, float]] = collections.OrderedDict()
_mem_cache_max = 1024

#: Number of ``.json`` files this process believes are on disk, or ``None``
#: until the inherited directory has been listed once. A fresh process knows
#: nothing about the cache a previous run left behind, so trusting a starting
#: zero would let a full directory take another full limit of writes before the
#: first scan. After that one listing, eviction is amortised by pruning to half
#: the limit, so a write pays for a scan only once the count has grown past
#: ``_mem_cache_max``.
_disk_entries: int | None = None

#: Largest response body the client will hold in memory. A server that declares
#: or streams more than this is refused instead of exhausting the process.
_MAX_RESPONSE_BYTES = 32 * 1024 * 1024
_RESPONSE_READ_CHUNK = 64 * 1024

#: Hard ceiling on one logical exchange: every attempt, every backoff and the
#: whole body. ``timeout_s`` bounds a single socket operation, so a server that
#: sends one byte just under it never trips the timer and can hold a call open
#: for as long as it likes. The intel callers configure 15-25 s per operation and
#: at most four attempts, whose worst legitimate sequence is 130 s (4 x 25 s plus
#: 3 x 10 s of backoff). 300 s leaves room for that and for the largest body this
#: module will hold: real intel feeds measured through it on 2026-10-27 arrived at
#: 1,129-5,459 KiB/s, and the slowest of those fills the 32 MiB ceiling in 29 s —
#: so the constant is a ~10x margin on the slowest link measured, and the
#: 109 KiB/s it implies (32 MiB / 300 s) is a floor, not a typical rate.
MAX_EXCHANGE_SECONDS = 300.0

# Encryption key is loaded once and reused for the process lifetime.
_enc_key_cache: bytes | None = None


def _parse_https(url: str) -> tuple[str, str]:
    u = urlparse(url)
    if u.scheme != "https":
        raise HttpError("Only https:// URLs are supported")
    host = u.hostname
    if not host:
        raise HttpError("Invalid URL host")
    path = u.path or "/"
    if u.query:
        path = path + "?" + u.query
    return host, path


def _cache_root() -> pathlib.Path:
    base = os.environ.get("XDG_CACHE_HOME")
    if base:
        root = pathlib.Path(base).expanduser()
    else:
        root = pathlib.Path.home() / ".cache"
    p = root / "dfs" / "http"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _cache_key(url: str, headers: dict[str, str] | None) -> str:
    hdrs = headers or {}
    norm = (
        url
        + "\n"
        + "\n".join(
            f"{k.lower()}:{v}" for k, v in sorted(hdrs.items(), key=lambda kv: kv[0].lower())
        )
    )
    return hashlib.sha256(norm.encode("utf-8", errors="ignore")).hexdigest()


def _cache_key_path() -> pathlib.Path:
    path = _cache_root() / "cache.key"
    if path.exists():
        return path
    key = os.urandom(32)
    # Create the key with its final mode in one step. Writing first and
    # chmod-ing after leaves the AES key that decrypts every cached response at
    # the process umask (0644) for the window between the two calls.
    # ``O_BINARY`` is load-bearing: without it a Windows descriptor translates
    # 0x0a to 0x0d 0x0a, so any key whose random bytes included a newline was
    # written 33 bytes long. AES-GCM accepts only 16/24/32-byte keys, so roughly
    # one installation in eight then failed every cache write and quietly stopped
    # caching — the mode was right and the key was wrong.
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(path, flags, 0o600)
    except FileExistsError:
        # Another process won the race; use the key it created.
        return path
    try:
        os.write(fd, key)
    finally:
        os.close(fd)
    return path


def _cache_key_bytes() -> bytes:
    global _enc_key_cache
    if _enc_key_cache is not None:
        return _enc_key_cache
    path = _cache_key_path()
    key = path.read_bytes()
    # An AES-256-GCM key is 32 bytes. Name a key of any other length instead of
    # letting every encryption fail inside the cipher and be logged as a cache
    # write failure: the operator can then delete one file and be done.
    if len(key) != 32:
        raise HttpError(
            f"HTTP cache key at {path} is {len(key)} bytes, expected 32; "
            "delete it to generate a new one"
        )
    _enc_key_cache = key
    return _enc_key_cache


def _encrypt_cache(url: str, data: bytes) -> bytes:
    try:
        from dfs.core.security import encrypt_bytes_aes256gcm
    except Exception as e:
        raise HttpError("Cache encryption unavailable") from e
    key = _cache_key_bytes()
    return encrypt_bytes_aes256gcm(key, data, associated_data=url.encode("utf-8"))


def _decrypt_cache(url: str, data: bytes) -> bytes:
    try:
        from dfs.core.security import decrypt_bytes_aes256gcm
    except Exception as e:
        raise HttpError("Cache decryption unavailable") from e
    key = _cache_key_bytes()
    return decrypt_bytes_aes256gcm(key, data, associated_data=url.encode("utf-8"))


def _cache_get(url: str, headers: dict[str, str] | None, *, ttl_s: float) -> bytes | None:
    if ttl_s <= 0:
        return None
    key = _cache_key(url, headers)
    now = time.time()

    # Fast path: in-memory cache hit.
    with _mem_cache_lock:
        entry = _mem_cache.get(key)
        if entry is not None:
            data, expires_at = entry
            if now <= expires_at:
                _mem_cache.move_to_end(key)
                return data
            # Expired — drop it.
            _mem_cache.pop(key, None)

    # Slow path: disk read + decrypt.
    path = _cache_root() / f"{key}.json"
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(obj, dict):
        return None
    exp = obj.get("expires_at")
    data_b64 = obj.get("data_b64")
    enc = obj.get("encrypted", False)
    if not isinstance(exp, (int, float)) or not isinstance(data_b64, str):
        return None
    if now > float(exp):
        return None
    try:
        raw = base64.b64decode(data_b64.encode("ascii"), validate=False)
        if enc:
            decrypted = _decrypt_cache(url, raw)
        else:
            decrypted = raw
    except Exception:
        return None

    # Populate in-memory cache for future hits.
    with _mem_cache_lock:
        _mem_cache[key] = (decrypted, float(exp))
        _mem_cache.move_to_end(key)
        while len(_mem_cache) > _mem_cache_max:
            _mem_cache.popitem(last=False)

    return decrypted


def _cache_put(
    url: str, headers: dict[str, str] | None, data: bytes, *, ttl_s: float, encrypt: bool = True
) -> None:
    if ttl_s <= 0:
        return
    key = _cache_key(url, headers)
    expires_at = time.time() + float(ttl_s)

    # Populate in-memory cache immediately.
    with _mem_cache_lock:
        _mem_cache[key] = (data, expires_at)
        _mem_cache.move_to_end(key)
        while len(_mem_cache) > _mem_cache_max:
            _mem_cache.popitem(last=False)

    # Evict only once the tracked file count passes the limit. Scanning the
    # directory after every write stat-ed every entry on a full cache, turning
    # a cache write into an O(n) pass; the counter makes the scan amortised.
    # The first write of a process is the exception: the directory was
    # inherited from an earlier run, so it is listed once, before this write is
    # added to it, rather than assumed empty.
    global _disk_entries
    if _disk_entries is None:
        _disk_entries = _count_disk_entries()

    # Write through to disk.
    path = _cache_root() / f"{key}.json"
    payload = data
    encrypted = False
    if encrypt:
        try:
            payload = _encrypt_cache(url, data)
            encrypted = True
        except Exception:
            log.warning("http_cache_encrypt_failed", exc_info=True, url=url)
            return
    obj = {
        "url": url,
        "expires_at": expires_at,
        "data_b64": base64.b64encode(payload).decode("ascii"),
        "encrypted": encrypted,
    }
    try:
        path.write_text(json.dumps(obj), encoding="utf-8")
    except Exception:
        log.warning("http_cache_write_failed", exc_info=True, url=url)
        return

    _disk_entries += 1
    if _disk_entries > _mem_cache_max:
        _evict_disk_cache()


def _count_disk_entries() -> int:
    """Count the cache files already on disk, once per process."""
    try:
        root = _cache_root()
        return sum(1 for p in root.iterdir() if p.suffix == ".json" and p.name != "cache.key")
    except Exception:  # an unreadable cache is treated as empty, not fatal
        return 0


def _evict_disk_cache() -> None:
    """Prune the disk cache to half its limit and re-sync the entry count."""
    global _disk_entries
    try:
        root = _cache_root()
        entries = sorted(
            (p for p in root.iterdir() if p.suffix == ".json" and p.name != "cache.key"),
            key=lambda p: p.stat().st_mtime,
        )
        keep = _mem_cache_max // 2
        for stale in entries[: max(0, len(entries) - keep)]:
            with contextlib.suppress(OSError):  # noqa: S110, SIM105 — best-effort cache cleanup
                stale.unlink(missing_ok=True)
        _disk_entries = min(len(entries), keep)
    except Exception:  # noqa: S110 — best-effort cache cleanup
        _disk_entries = 0


def _parse_retry_after(v: str | None) -> float | None:
    if not v:
        return None
    s = v.strip()
    if not s:
        return None
    try:
        return float(int(s))
    except Exception:
        return None


def _sleep_backoff(
    attempt: int, *, base_s: float = 0.5, max_s: float = 10.0, retry_after_s: float | None = None
) -> None:
    if retry_after_s is not None and retry_after_s > 0:
        time.sleep(min(float(retry_after_s), max_s))
        return
    exp = base_s * (2 ** max(0, attempt - 1))
    jitter = random.random() * 0.1  # nosec B311
    time.sleep(min(exp + jitter, max_s))


def _rate_limit(host: str, rate_limit_per_s: float) -> None:
    if rate_limit_per_s <= 0:
        return
    min_interval = 1.0 / rate_limit_per_s
    while True:
        with _rate_lock:
            last = _rate_last_call.get(host)
            now = time.monotonic()
            if last is None:
                _rate_last_call[host] = now
                return
            wait = min_interval - (now - last)
            if wait <= 0:
                _rate_last_call[host] = now
                return
        # Sleep outside the lock: holding it serialised every HTTP caller in
        # the process, not just the ones sharing this host. Re-acquiring and
        # re-checking keeps the per-host interval correct when several threads
        # wake at once.
        time.sleep(wait)


def _over_ceiling(url: str) -> HttpError:
    return HttpError(f"HTTP response for {url} exceeds the {_MAX_RESPONSE_BYTES}-byte ceiling")


def _exchange_deadline(url: str, seconds: float) -> HttpError:
    return HttpError(f"HTTP exchange for {url} exceeded the {seconds:g}s exchange deadline")


def _exchange_seconds(deadline_s: float | None, *, url: str) -> float:
    """Return the ceiling for one exchange, in seconds.

    ``None`` means ``MAX_EXCHANGE_SECONDS``, resolved here rather than in a
    signature default so the constant stays visible and patchable. A caller on
    an unusually slow link raises it explicitly.

    Zero, negative and non-finite values are refused: a deadline of zero expires
    before the first byte, and an infinite one silently removes the bound this
    function exists to enforce.
    """
    seconds = MAX_EXCHANGE_SECONDS if deadline_s is None else float(deadline_s)
    if not math.isfinite(seconds) or seconds <= 0:
        raise HttpError(
            f"HTTP exchange deadline must be a positive number of seconds, got {deadline_s!r}"
        )
    return seconds


def _read_capped(
    resp: Any,
    *,
    url: str,
    deadline: float | None = None,
    limit_s: float = MAX_EXCHANGE_SECONDS,
) -> bytes:
    """Read a response body, refusing anything over ``_MAX_RESPONSE_BYTES``.

    ``read1`` returns what the socket has rather than waiting for the whole
    body, so a server that declares a huge ``Content-Length`` or drip-feeds one
    is stopped at the ceiling instead of being buffered in memory.

    Without ``read1`` the reader is asked for ``_RESPONSE_READ_CHUNK`` bytes at a
    time — ``http.client``'s bounded ``read(amt)`` — because an argument-less
    ``read()`` returns the whole body: a one-byte-forever server either raised
    ``TypeError`` (reported as the generic ``HTTP GET failed``, naming no
    ceiling) or buffered until the process died. Only a reader that takes no
    amount at all falls back to one whole-body read, and that result is bounded
    after the fact.
    """
    reader = getattr(resp, "read1", None) or getattr(resp, "read", None)
    if reader is None:
        raise HttpError(f"cannot read the HTTP response for {url}")
    chunks: list[bytes] = []
    total = 0
    while True:
        # Checked before each read, so a server that keeps the socket alive with
        # one byte at a time is stopped by the exchange deadline rather than by
        # a per-operation timeout it never trips.
        if deadline is not None and time.monotonic() > deadline:
            raise _exchange_deadline(url, limit_s)
        try:
            chunk = reader(_RESPONSE_READ_CHUNK)
        except TypeError:
            # No amount argument: there is no way to ask for less, so take the
            # body once and refuse it if it is already over the ceiling.
            whole = reader()
            total += len(whole)
            if total > _MAX_RESPONSE_BYTES:
                raise _over_ceiling(url) from None
            chunks.append(whole)
            break
        if not chunk:
            break
        total += len(chunk)
        if total > _MAX_RESPONSE_BYTES:
            raise _over_ceiling(url)
        chunks.append(chunk)
    return b"".join(chunks)


def _authorize_http(
    intent: ExecutionIntent | None,
    gateway: ExecutionGateway | None,
    *,
    method: str,
    url: str,
) -> bool:
    if intent is None:
        return False
    (gateway or ExecutionGateway()).authorize_external_http(intent, method=method, url=url)
    return intent.mode == "dry-run"


def http_get(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout_s: float = 20.0,
    max_attempts: int = 3,
    cache_ttl_s: float = 0.0,
    rate_limit_per_s: float = 0.0,
    cache_sensitive: bool = False,
    execution_intent: ExecutionIntent | None = None,
    execution_gateway: ExecutionGateway | None = None,
    deadline_s: float | None = None,
) -> bytes:
    """Perform an HTTPS GET with retry/backoff and optional caching.

    Args:
        url: HTTPS URL.
        headers: Optional HTTP headers.
        timeout_s: Per-attempt timeout.
        max_attempts: Max attempts including the first.
        cache_ttl_s: If >0, enables filesystem caching for this duration.
        deadline_s: Ceiling for the whole exchange — every attempt, every backoff
            and the body — in seconds. ``None`` uses ``MAX_EXCHANGE_SECONDS``; a
            link too slow for that passes a larger value.

    Returns:
        Raw response bytes.

    Raises:
        HttpError: On invalid URLs, an unusable ``deadline_s``, a body over the
            response ceiling, an exchange past its deadline, HTTP 4xx, or
            exhausted retries.
    """
    seconds = _exchange_seconds(deadline_s, url=url)
    if _authorize_http(execution_intent, execution_gateway, method="GET", url=url):
        return b""
    if cache_sensitive:
        cache_ttl_s = 0.0
    cached = _cache_get(url, headers, ttl_s=cache_ttl_s)
    if cached is not None:
        return cached

    host, path = _parse_https(url)
    ctx = ssl.create_default_context()
    deadline = time.monotonic() + seconds
    attempt = 0
    while True:
        if time.monotonic() > deadline:
            raise _exchange_deadline(url, seconds)
        attempt += 1
        _rate_limit(host, rate_limit_per_s)
        conn = http.client.HTTPSConnection(host, timeout=timeout_s, context=ctx)
        try:
            conn.request("GET", path, headers=headers or {})
            resp = conn.getresponse()
            data = _read_capped(resp, url=url, deadline=deadline, limit_s=seconds)
            if resp.status == 429 or resp.status >= 500:
                if attempt < max_attempts:
                    ra = _parse_retry_after(resp.getheader("Retry-After"))
                    log.warning(
                        "http_retry",
                        url=url,
                        status=resp.status,
                        attempt=attempt,
                        max_attempts=max_attempts,
                    )
                    _sleep_backoff(attempt, retry_after_s=ra)
                    continue
            if resp.status >= 400:
                snippet = data[:400].decode("utf-8", errors="ignore")
                raise HttpError(f"HTTP {resp.status} {host}{path} {snippet}".strip())
            _cache_put(url, headers, data, ttl_s=cache_ttl_s, encrypt=True)
            return data
        except HttpError:
            raise
        except Exception as e:
            if attempt >= max_attempts:
                raise HttpError(f"HTTP GET failed: {host}{path}") from e
            log.warning(
                "http_retry_exception",
                exc_info=True,
                url=url,
                attempt=attempt,
                max_attempts=max_attempts,
            )
            _sleep_backoff(attempt)
        finally:
            conn.close()


def http_get_json(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout_s: float = 20.0,
    max_attempts: int = 3,
    cache_ttl_s: float = 0.0,
    rate_limit_per_s: float = 0.0,
    cache_sensitive: bool = False,
    execution_intent: ExecutionIntent | None = None,
    execution_gateway: ExecutionGateway | None = None,
    deadline_s: float | None = None,
) -> Any:
    """Perform an HTTPS GET and decode JSON.

    Returns:
        Decoded JSON value (dict/list/str/number/bool/null).
    """
    raw = http_get(
        url,
        headers=headers,
        timeout_s=timeout_s,
        max_attempts=max_attempts,
        cache_ttl_s=cache_ttl_s,
        rate_limit_per_s=rate_limit_per_s,
        cache_sensitive=cache_sensitive,
        execution_intent=execution_intent,
        execution_gateway=execution_gateway,
        deadline_s=deadline_s,
    )
    return json.loads(raw.decode("utf-8", errors="ignore") or "null")


def http_post_json(
    url: str,
    payload: dict[str, Any],
    *,
    headers: dict[str, str] | None = None,
    timeout_s: float = 20.0,
    max_attempts: int = 3,
    cache_ttl_s: float = 0.0,
    rate_limit_per_s: float = 0.0,
    cache_sensitive: bool = False,
    execution_intent: ExecutionIntent | None = None,
    execution_gateway: ExecutionGateway | None = None,
    deadline_s: float | None = None,
) -> Any:
    """Perform an HTTPS POST with a JSON body, optional caching, and retries.

    The cache key includes a hash of the request payload when caching is enabled.
    ``deadline_s`` bounds the whole exchange, as in ``http_get``.
    """
    seconds = _exchange_seconds(deadline_s, url=url)
    if _authorize_http(execution_intent, execution_gateway, method="POST", url=url):
        return None
    if cache_sensitive:
        cache_ttl_s = 0.0
    if cache_ttl_s > 0:
        key_headers = dict(headers or {})
        key_headers["__dfs_payload_sha256"] = hashlib.sha256(
            json.dumps(payload, sort_keys=True).encode("utf-8", errors="ignore")
        ).hexdigest()
        cached = _cache_get(url, key_headers, ttl_s=cache_ttl_s)
        if cached is not None:
            return json.loads(cached.decode("utf-8", errors="ignore") or "null")

    host, path = _parse_https(url)
    ctx = ssl.create_default_context()
    body = json.dumps(payload).encode("utf-8")
    hdrs = {"Content-Type": "application/json", "Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    deadline = time.monotonic() + seconds
    attempt = 0
    while True:
        if time.monotonic() > deadline:
            raise _exchange_deadline(url, seconds)
        attempt += 1
        _rate_limit(host, rate_limit_per_s)
        conn = http.client.HTTPSConnection(host, timeout=timeout_s, context=ctx)
        try:
            conn.request("POST", path, body=body, headers=hdrs)
            resp = conn.getresponse()
            data = _read_capped(resp, url=url, deadline=deadline, limit_s=seconds)
            if resp.status == 429 or resp.status >= 500:
                if attempt < max_attempts:
                    ra = _parse_retry_after(resp.getheader("Retry-After"))
                    log.warning(
                        "http_retry",
                        url=url,
                        status=resp.status,
                        attempt=attempt,
                        max_attempts=max_attempts,
                    )
                    _sleep_backoff(attempt, retry_after_s=ra)
                    continue
            if resp.status >= 400:
                snippet = data[:400].decode("utf-8", errors="ignore")
                raise HttpError(f"HTTP {resp.status} {host}{path} {snippet}".strip())
            if cache_ttl_s > 0:
                _cache_put(url, key_headers, data, ttl_s=cache_ttl_s, encrypt=True)
            return json.loads(data.decode("utf-8", errors="ignore") or "null")
        except HttpError:
            raise
        except Exception as e:
            if attempt >= max_attempts:
                raise HttpError(f"HTTP POST failed: {host}{path}") from e
            log.warning(
                "http_retry_exception",
                exc_info=True,
                url=url,
                attempt=attempt,
                max_attempts=max_attempts,
            )
            _sleep_backoff(attempt)
        finally:
            conn.close()
