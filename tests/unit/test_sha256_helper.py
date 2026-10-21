"""One definition of "this file's SHA-256", and one failure contract for it.

Four copies of ``_sha256_file`` existed with two signatures (scan F-3). Two of
them returned ``(digest, size)`` and two a bare string, so "what is this file's
hash" had four answers, and the custody log's answer for an unreadable file was
the literal ``"unreadable"`` — a digest that string-compares equal for every
unreadable file, in the one record a forensic report is judged by.

These tests are the reason a future refactor cannot quietly reintroduce a second
answer: the duplicate-definition check walks the shipped package.
"""

from __future__ import annotations

import hashlib
import pathlib

import pytest

from dfs.core.custody import clear_log, list_entries, log_pull, log_push
from dfs.core.hashing import sha256_file

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


def test_returns_the_digest_and_the_size_of_the_bytes_hashed(tmp_path: pathlib.Path) -> None:
    sample = tmp_path / "evidence.bin"
    sample.write_bytes(b"original evidence bytes")

    digest, size = sha256_file(sample)

    assert digest == hashlib.sha256(b"original evidence bytes").hexdigest()
    assert size == len(b"original evidence bytes")


def test_the_chunk_loop_counts_every_byte(tmp_path: pathlib.Path) -> None:
    """A hash that reads in 1 MiB chunks must still count the trailing partial chunk."""
    sample = tmp_path / "large.bin"
    payload = b"a" * (1 << 20) + b"b" * 12345
    sample.write_bytes(payload)

    digest, size = sha256_file(sample)

    assert digest == hashlib.sha256(payload).hexdigest()
    assert size == len(payload)


def test_an_unreadable_file_raises_instead_of_returning_a_digest(tmp_path: pathlib.Path) -> None:
    with pytest.raises(OSError):
        sha256_file(tmp_path / "does-not-exist.bin")


def test_the_package_has_exactly_one_definition_of_the_helper() -> None:
    definitions = [
        path.relative_to(REPO_ROOT).as_posix()
        for path in sorted((REPO_ROOT / "dfs").rglob("*.py"))
        if "def sha256_file(" in path.read_text(encoding="utf-8", errors="replace")
        or "def _sha256_file(" in path.read_text(encoding="utf-8", errors="replace")
    ]

    assert definitions == ["dfs/core/hashing.py"]


def test_the_custody_log_refuses_to_record_a_placeholder_digest(tmp_path: pathlib.Path) -> None:
    """A pull whose local file vanished must fail, not log "unreadable" as its hash."""
    clear_log()
    with pytest.raises(OSError):
        log_pull(
            serial="SERIAL",
            remote_path="/data/evidence.db",
            local_path=tmp_path / "never-written.db",
        )

    assert list_entries() == []


def test_a_push_of_an_unreadable_file_also_refuses(tmp_path: pathlib.Path) -> None:
    """The same rule has to hold for pushes; only pulls were pinned."""
    clear_log()
    with pytest.raises(OSError):
        log_push(
            serial="SERIAL",
            local_path=tmp_path / "never-written.bin",
            remote_path="/data/inbox/never-written.bin",
        )

    assert list_entries() == []
