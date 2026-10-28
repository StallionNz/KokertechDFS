"""Tests for the in-memory HTTP cache layer, encryption-key caching, and disk eviction."""

from __future__ import annotations

import base64
import collections
import json
import os
import pathlib
import stat
import time

import pytest

from dfs.core import http as http_mod


def _reset_cache_state() -> None:
    """Clear global in-memory cache state between tests."""
    with http_mod._mem_cache_lock:
        http_mod._mem_cache.clear()
    http_mod._enc_key_cache = None
    # ``None`` is the real cold-start state: the directory has not been listed
    # yet, so the next write reconciles the count instead of trusting zero.
    http_mod._disk_entries = None


def test_in_memory_cache_hit_avoids_disk(monkeypatch, tmp_path: pathlib.Path) -> None:
    """After a disk-backed cache put, the second get should not touch disk."""
    _reset_cache_state()
    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)

    url = "https://cache.example.com/data"
    headers = {"X-Token": "abc"}
    data = b"payload-bytes"

    # Put — should write to both memory and disk.
    http_mod._cache_put(url, headers, data, ttl_s=300.0, encrypt=False)
    disk_file = tmp_path / f"{http_mod._cache_key(url, headers)}.json"
    assert disk_file.exists()

    # Remove the disk file to prove the next get uses memory only.
    disk_file.unlink()
    assert not disk_file.exists()

    result = http_mod._cache_get(url, headers, ttl_s=300.0)
    assert result == data


def test_in_memory_cache_expires(monkeypatch, tmp_path: pathlib.Path) -> None:
    """In-memory entries should be discarded once their TTL expires."""
    _reset_cache_state()
    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)

    url = "https://cache.example.com/expire"
    data = b"short-lived"
    http_mod._cache_put(url, None, data, ttl_s=300.0, encrypt=False)

    # Immediately — should hit.
    assert http_mod._cache_get(url, None, ttl_s=300.0) == data

    # Remove disk file so the only copy is in memory.
    disk_file = tmp_path / f"{http_mod._cache_key(url, None)}.json"
    disk_file.unlink()

    # Backdate the in-memory entry to simulate expiry.
    key = http_mod._cache_key(url, None)
    with http_mod._mem_cache_lock:
        http_mod._mem_cache[key] = (data, time.time() - 10)

    # Should return None — memory expired, disk gone.
    assert http_mod._cache_get(url, None, ttl_s=300) is None


def test_encryption_key_cached_in_memory(monkeypatch, tmp_path: pathlib.Path) -> None:
    """The encryption key should be read from disk only once."""
    _reset_cache_state()
    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)

    read_count = 0
    original_read = pathlib.Path.read_bytes

    def counting_read(self: pathlib.Path) -> bytes:
        nonlocal read_count
        if self.name == "cache.key":
            read_count += 1
        return original_read(self)

    monkeypatch.setattr(pathlib.Path, "read_bytes", counting_read)

    # First call — should read from disk.
    key1 = http_mod._cache_key_bytes()
    assert read_count == 1

    # Second call — should return cached value without disk read.
    key2 = http_mod._cache_key_bytes()
    assert read_count == 1
    assert key1 == key2


def test_cache_key_is_created_with_owner_only_mode(monkeypatch, tmp_path: pathlib.Path) -> None:
    """The key must never exist at the umask default, even briefly."""
    _reset_cache_state()
    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)

    def _no_chmod(*_args, **_kwargs):
        raise AssertionError("the key must be created with its final mode")

    monkeypatch.setattr(http_mod.os, "chmod", _no_chmod)

    path = http_mod._cache_key_path()

    assert path.exists()
    assert len(path.read_bytes()) == 32
    if os.name != "nt":
        assert stat.S_IMODE(path.stat().st_mode) & 0o077 == 0


def test_a_key_containing_a_newline_byte_is_written_verbatim(
    monkeypatch, tmp_path: pathlib.Path
) -> None:
    """The key is 32 random bytes, and random bytes include ``0x0a``.

    A descriptor opened without ``O_BINARY`` translates ``0x0a`` to ``0x0d
    0x0a`` on Windows, so roughly one key in eight was written as 33 bytes or
    more. AES-GCM accepts only 16/24/32-byte keys, so every cache write then
    failed and the HTTP cache quietly stopped caching for that installation.
    """
    _reset_cache_state()
    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)
    monkeypatch.setattr(http_mod.os, "urandom", lambda count: b"\n" * count)

    path = http_mod._cache_key_path()

    assert path.read_bytes() == b"\n" * 32
    assert len(http_mod._cache_key_bytes()) == 32


def test_a_corrupt_key_length_is_named_not_swallowed(monkeypatch, tmp_path: pathlib.Path) -> None:
    """An existing 33-byte key must say what is wrong, not fail inside the cipher."""
    _reset_cache_state()
    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)
    (tmp_path / "cache.key").write_bytes(b"\r\n" * 16 + b"\r")

    with pytest.raises(http_mod.HttpError, match="33 bytes, expected 32"):
        http_mod._cache_key_bytes()


def test_disk_eviction_scans_are_amortised(monkeypatch, tmp_path: pathlib.Path) -> None:
    """A full cache must not re-stat every entry on every write."""
    _reset_cache_state()
    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)

    original_max = http_mod._mem_cache_max
    http_mod._mem_cache_max = 5
    http_mod._disk_entries = 0
    scans: list[None] = []
    original_evict = http_mod._evict_disk_cache

    def counting_evict() -> None:
        scans.append(None)
        original_evict()

    monkeypatch.setattr(http_mod, "_evict_disk_cache", counting_evict)
    try:
        for i in range(20):
            http_mod._cache_put(
                f"https://amortised.example.com/{i}", None, b"x", ttl_s=600.0, encrypt=False
            )

        assert len(scans) < 20
        assert len(scans) <= 5
    finally:
        http_mod._mem_cache_max = original_max
        _reset_cache_state()


def test_a_cache_left_by_an_earlier_process_is_counted_before_the_next_write(
    monkeypatch, tmp_path: pathlib.Path
) -> None:
    """The counter starts at zero in every new process, not at what is on disk.

    A process that inherited a full cache directory trusted that zero, so a
    cache left at the limit bought another whole limit of writes before the
    first scan, and a directory left oversized by an older limit stayed
    oversized until the counter crossed the limit a second time.
    """
    _reset_cache_state()
    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)

    original_max = http_mod._mem_cache_max
    http_mod._mem_cache_max = 5
    try:
        for i in range(7):
            (tmp_path / f"left-behind-{i}.json").write_text("{}", encoding="utf-8")

        http_mod._cache_put(
            "https://cold-start.example.com/1", None, b"x", ttl_s=600.0, encrypt=False
        )

        disk_files = [p for p in tmp_path.iterdir() if p.suffix == ".json"]
        assert len(disk_files) <= http_mod._mem_cache_max
        assert http_mod._disk_entries == min(len(disk_files), http_mod._mem_cache_max // 2)
    finally:
        http_mod._mem_cache_max = original_max
        _reset_cache_state()


def test_disk_eviction_removes_oldest_files(monkeypatch, tmp_path: pathlib.Path) -> None:
    """When disk cache exceeds _mem_cache_max, oldest files should be evicted."""
    _reset_cache_state()
    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)

    original_max = http_mod._mem_cache_max
    http_mod._mem_cache_max = 5
    try:
        # Write 7 cache entries to disk.
        for i in range(7):
            url = f"https://evict.example.com/{i}"
            http_mod._cache_put(url, None, f"val-{i}".encode(), ttl_s=600.0, encrypt=False)

        # After eviction, at most _mem_cache_max disk files should remain.
        disk_files = [
            p for p in tmp_path.iterdir() if p.suffix == ".json" and p.name != "cache.key"
        ]
        assert len(disk_files) <= http_mod._mem_cache_max
    finally:
        http_mod._mem_cache_max = original_max
        _reset_cache_state()


def test_cache_put_populates_memory_for_subsequent_get(monkeypatch, tmp_path: pathlib.Path) -> None:
    """A put should make subsequent gets return the in-memory copy without disk I/O."""
    _reset_cache_state()
    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)

    url = "https://cache.example.com/populate"
    data = b"hello-world"
    http_mod._cache_put(url, None, data, ttl_s=600.0, encrypt=False)

    key = http_mod._cache_key(url, None)
    with http_mod._mem_cache_lock:
        assert key in http_mod._mem_cache
        cached_data, expires_at = http_mod._mem_cache[key]
    assert cached_data == data
    assert expires_at > time.time()


def test_mem_cache_lru_eviction_under_pressure(monkeypatch, tmp_path: pathlib.Path) -> None:
    """In-memory cache should evict oldest entries when exceeding _mem_cache_max."""
    _reset_cache_state()
    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)

    original_max = http_mod._mem_cache_max
    http_mod._mem_cache_max = 3
    try:
        for i in range(5):
            url = f"https://lru.example.com/{i}"
            http_mod._cache_put(url, None, f"data-{i}".encode(), ttl_s=600.0, encrypt=False)

        with http_mod._mem_cache_lock:
            assert len(http_mod._mem_cache) <= http_mod._mem_cache_max
            # The two oldest should have been evicted.
            assert http_mod._cache_key("https://lru.example.com/0", None) not in http_mod._mem_cache
            assert http_mod._cache_key("https://lru.example.com/1", None) not in http_mod._mem_cache
            # The two newest should still be present.
            assert http_mod._cache_key("https://lru.example.com/4", None) in http_mod._mem_cache
            assert http_mod._cache_key("https://lru.example.com/3", None) in http_mod._mem_cache
    finally:
        http_mod._mem_cache_max = original_max
        _reset_cache_state()
