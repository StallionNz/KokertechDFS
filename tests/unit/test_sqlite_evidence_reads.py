"""Every evidence database is opened through the read-only helper.

The rule is written once, in ``dfs/core/sqlite_io.py``: a read-write open lets
SQLite checkpoint a WAL or roll back a hot journal, after which the file no longer
hashes to what the case recorded and the custody verdict reports tampering on
evidence nobody touched. A ``mode=ro`` open protects the bytes but not the
directory — SQLite still creates ``-wal`` and ``-shm`` beside a WAL-mode database
— so the helper reads alongside a private copy when it has to, and that is the
only way a parser may open evidence.

Behavioural tests pin the outcome on a WAL copy
(``test_forensics_sqlite_analyzer.py``, ``test_extraction_browser.py``); this one
keeps the rest of the tree on the same rule, including a parser written later.

Tool-owned databases are the exception, and only these: the IOC cache and the
case store are written by design.
"""

from __future__ import annotations

import pathlib
import sqlite3
import tempfile

# covers: dfs.core.sqlite_io
from dfs.core.sqlite_io import open_evidence_db

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_EVIDENCE_PACKAGES = ("dfs/modules/extraction", "dfs/modules/forensics", "dfs/modules/credentials")
_TOOL_OWNED = {"dfs/modules/intelligence/ioc_db.py", "dfs/core/_case_store.py"}


def _source_files() -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    for package in _EVIDENCE_PACKAGES:
        files.extend(sorted((_ROOT / package).rglob("*.py")))
    return files


def test_every_reader_in_the_evidence_packages_opens_through_the_helper() -> None:
    """A parser may not open evidence with a bare ``sqlite3.connect``.

    ``mode=ro`` alone is not enough: it leaves SQLite free to create the WAL
    index beside the evidence, so a parser that bypasses the helper can pass a
    hash check and still add files to a case directory.
    """
    offenders: list[str] = []
    helper_calls = 0
    for path in _source_files():
        relative = path.relative_to(_ROOT).as_posix()
        if relative in _TOOL_OWNED:
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        for index, line in enumerate(lines):
            # A formatted call may wrap onto the next lines; read a small window
            # rather than demand the argument sit on the same line.
            window = " ".join(lines[index : index + 3])
            if "open_evidence_db(" in window and "def open_evidence_db" not in window:
                helper_calls += 1
            if "sqlite3.connect(" not in line:
                continue
            offenders.append(f"{relative}:{index + 1}: {line.strip()}")

    assert helper_calls, "no open_evidence_db call sites found — the scan is broken"
    assert offenders == []


def test_a_private_copy_is_removed_when_the_connection_is_closed(
    tmp_path: pathlib.Path,
) -> None:
    """The temporary copy a WAL read needs must not outlive the connection."""
    live = tmp_path / "live"
    live.mkdir()
    db = live / "app.db"
    con = sqlite3.connect(db)
    try:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("CREATE TABLE messages (body TEXT)")
        con.executemany("INSERT INTO messages VALUES (?)", [(f"m{i}",) for i in range(50)])
        con.commit()
        # A copy taken while the log is still open: rows live only in the wal.
        evidence_dir = tmp_path / "evidence"
        evidence_dir.mkdir()
        for suffix in ("", "-wal"):
            source = pathlib.Path(str(db) + suffix)
            (evidence_dir / (db.name + suffix)).write_bytes(source.read_bytes())
    finally:
        con.close()

    temp_root = pathlib.Path(tempfile.gettempdir())
    before = set(temp_root.glob("dfs-evidence-*"))

    connection = open_evidence_db(evidence_dir / "app.db")
    created = set(temp_root.glob("dfs-evidence-*")) - before
    try:
        assert connection.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 50
        assert len(created) == 1, created
    finally:
        connection.close()

    assert not created.pop().exists()
