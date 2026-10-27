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

import os
import pathlib
import sqlite3
import subprocess
import sys
import tempfile
import time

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


def _wal_evidence(tmp_path: pathlib.Path, *, in_case: bool) -> pathlib.Path:
    """Create a WAL-mode database, copy it aside with its log, return the copy.

    The copy is made while the writing connection is still open, so the rows
    exist only in the log: closing the writer first would checkpoint the log
    into the database and the read would never need the sidecar path.
    """
    case_dir = tmp_path / "case" if in_case else tmp_path
    evidence_dir = case_dir / "evidence"
    evidence_dir.mkdir(parents=True)
    if in_case:
        (case_dir / "case_manifest.json").write_text("{}", encoding="utf-8")
    live = tmp_path / "live.db"
    con = sqlite3.connect(live)
    try:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("CREATE TABLE messages (body TEXT)")
        con.executemany("INSERT INTO messages VALUES (?)", [(f"m{i}",) for i in range(50)])
        con.commit()
        # Copy while the log is still open: the rows live only in the wal.
        for suffix in ("", "-wal"):
            source = pathlib.Path(str(live) + suffix)
            (evidence_dir / ("app.db" + suffix)).write_bytes(source.read_bytes())
    finally:
        con.close()
    return evidence_dir / "app.db"


def test_a_private_copy_stays_inside_the_case(tmp_path: pathlib.Path) -> None:
    """Evidence copied for a WAL read must not land in the system temp directory.

    A killed parse left a cleartext copy of the evidence in ``%TEMP%``: outside
    the case, the manifest and the bundle, and readable by another local user.
    """
    evidence = _wal_evidence(tmp_path, in_case=True)
    temp_root = pathlib.Path(tempfile.gettempdir())
    before = set(temp_root.glob("dfs-evidence-*"))

    connection = open_evidence_db(evidence)
    created = set(temp_root.glob("dfs-evidence-*")) - before
    try:
        assert connection.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 50
        assert created == set(), f"evidence copy escaped to temp: {created}"
        scratch = tmp_path / "case" / ".dfs-evidence"
        assert scratch.is_dir()
        assert list(scratch.iterdir()), "no private copy was made inside the case"
    finally:
        connection.close()

    assert not (tmp_path / "case" / ".dfs-evidence").exists()


def test_a_private_copy_is_registered_for_crash_cleanup(
    tmp_path: pathlib.Path, monkeypatch
) -> None:
    """The copy is registered on creation and unregistered on close.

    ``close`` covers the normal path; the registration is what covers a process
    that dies mid-parse, which is the path that used to leave the copy behind.
    """
    from dfs.core import sqlite_io

    evidence = _wal_evidence(tmp_path, in_case=False)
    registered: list[pathlib.Path] = []
    unregistered: list[pathlib.Path] = []
    monkeypatch.setattr(sqlite_io, "register_temp_path", registered.append)
    monkeypatch.setattr(sqlite_io, "unregister_temp_path", unregistered.append)

    connection = open_evidence_db(evidence)
    assert len(registered) == 1
    assert registered[0].is_dir()
    try:
        assert connection.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 50
    finally:
        connection.close()

    assert unregistered == registered
    assert not registered[0].exists()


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


#: A reader that opens the evidence and then does not exit. The parent kills it
#: while the copy is open, which is the crash this test is about: no ``close()``,
#: no ``atexit``, no chance to tidy up.
_KILLED_READER = """
import pathlib, sys, time
from dfs.core.sqlite_io import open_evidence_db

connection = open_evidence_db(pathlib.Path(sys.argv[1]))
connection.execute("SELECT COUNT(*) FROM messages").fetchone()
pathlib.Path(sys.argv[2]).write_text("open", encoding="utf-8")
time.sleep(120)
"""


def test_a_killed_read_leaves_no_evidence_copy_in_the_temp_directory(
    tmp_path: pathlib.Path,
) -> None:
    """A process killed mid-parse must not strand a cleartext copy in ``%TEMP%``.

    ``close()`` and the exit hook both cover an orderly exit. ``kill()`` covers
    neither — on Windows it is ``TerminateProcess`` and on POSIX it is SIGKILL,
    so no cleanup hook runs at all. What protects this path is *where* the copy is
    made: inside the case, so the worst outcome is a copy an examiner can find
    inside the custody boundary rather than one in a shared scratch directory
    that no acquisition log mentions.
    """
    evidence = _wal_evidence(tmp_path, in_case=True)
    case_dir = tmp_path / "case"
    marker = tmp_path / "reader-open"
    temp_root = pathlib.Path(tempfile.gettempdir())
    before = {path.name for path in temp_root.glob("dfs-evidence-*")}

    reader = subprocess.Popen(  # noqa: S603 - fixed argv, project interpreter
        [sys.executable, "-c", _KILLED_READER, str(evidence), str(marker)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env={**os.environ, "PYTHONPATH": str(_ROOT)},
    )
    try:
        deadline = time.monotonic() + 120.0
        while not marker.exists() and reader.poll() is None and time.monotonic() < deadline:
            time.sleep(0.05)
        if not marker.exists():
            out, err = reader.communicate(timeout=10)
            raise AssertionError(f"the reader never opened the evidence: {out}{err}")

        leaked = {path.name for path in temp_root.glob("dfs-evidence-*")} - before
        assert leaked == set(), f"a live read put the evidence copy in temp: {leaked}"

        # The copy exists and is inside the case while the reader is still alive.
        scratch = case_dir / ".dfs-evidence"
        assert scratch.is_dir(), "the kill test would be vacuous without a private copy"
        assert list(scratch.iterdir())
    finally:
        reader.kill()
        reader.wait(timeout=30)
        reader.stdout.close()
        reader.stderr.close()

    assert {path.name for path in temp_root.glob("dfs-evidence-*")} == before

    # Whatever the killed reader left behind is inside the case, where the
    # examiner can find it, and cannot be mistaken for a system-temp leftover.
    leftovers = list((case_dir / ".dfs-evidence").glob("read-*"))
    assert leftovers, "expected the killed reader's copy to remain inside the case"
    assert all(case_dir in path.parents for path in leftovers)
