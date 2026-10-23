"""Evidence databases are opened read-only, with no read-write fallback.

A parser that opens an evidence copy read-write can rewrite it (SQLite journal
recovery, a stray ``-wal`` beside it), so the artifact stops matching the hash
logged for it. Every open must carry ``mode=ro``, and an open that fails must be
a recorded failure rather than a silent second attempt.
"""

from __future__ import annotations

import pathlib
import sqlite3

import pytest

from dfs.modules.credentials._keystore_inventory import parse_keystore2_sqlite
from dfs.modules.credentials._passkey_exports import parse_passkeys_from_sqlite
from dfs.modules.credentials.pin import _extract_salt_from_locksettings_db


class _Recorder:
    """Minimal stand-in for the AcquisitionLog the parser records failures to."""

    def __init__(self, sink: list[tuple[str, BaseException]]) -> None:
        self._sink = sink

    def record(self, *, source: str, operation: str, error: BaseException) -> None:
        self._sink.append((operation, error))


def _sqlite_file(path: pathlib.Path) -> pathlib.Path:
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE unrelated (x)")
    con.commit()
    con.close()
    return path


def _locksettings_db(path: pathlib.Path) -> pathlib.Path:
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE locksettings (name TEXT, value TEXT)")
    con.execute("INSERT INTO locksettings VALUES ('lockscreen.password_salt', '42')")
    con.commit()
    con.close()
    return path


def _spy_on_connect(monkeypatch: pytest.MonkeyPatch) -> list[tuple[tuple, dict]]:
    calls: list[tuple[tuple, dict]] = []
    real_connect = sqlite3.connect

    def spy(*args, **kwargs):
        calls.append((args, kwargs))
        return real_connect(*args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", spy)
    return calls


def test_locksettings_is_opened_read_only(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    db = _locksettings_db(tmp_path / "locksettings.db")
    calls = _spy_on_connect(monkeypatch)

    assert _extract_salt_from_locksettings_db(db) == 42

    assert len(calls) == 1, calls
    args, kwargs = calls[0]
    assert "mode=ro" in str(args[0])
    assert kwargs.get("uri") is True


def test_keystore_is_opened_read_only(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    db = _sqlite_file(tmp_path / "keystore2.db")
    calls = _spy_on_connect(monkeypatch)

    parse_keystore2_sqlite(db)

    assert len(calls) == 1, calls
    args, kwargs = calls[0]
    assert "mode=ro" in str(args[0])
    assert kwargs.get("uri") is True


def test_a_passkey_open_that_fails_is_recorded_and_never_retried(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    """No read-write second attempt: a failed open is the answer."""
    db = _sqlite_file(tmp_path / "Web Data")

    attempts: list[tuple[tuple, dict]] = []

    def failing_connect(*args, **kwargs):
        attempts.append((args, kwargs))
        raise sqlite3.OperationalError("attempt to write a readonly database")

    monkeypatch.setattr(sqlite3, "connect", failing_connect)

    records: list[tuple[str, BaseException]] = []
    assert parse_passkeys_from_sqlite(db, log=_Recorder(records)) == []

    assert len(attempts) == 1, "a failed read-only open must not be retried read-write"
    args, kwargs = attempts[0]
    assert "mode=ro" in str(args[0])
    assert kwargs.get("uri") is True
    assert records and records[0][0] == "open database"
    assert isinstance(records[0][1], sqlite3.OperationalError)
