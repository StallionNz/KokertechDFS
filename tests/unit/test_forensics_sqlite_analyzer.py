import pathlib
import shutil
import sqlite3

from dfs.core.hashing import sha256_file
from dfs.modules.forensics.sqlite_analyzer import analyze_sqlite


def test_analyze_sqlite_tables(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "x.db"
    con = sqlite3.connect(str(db))
    try:
        con.execute("CREATE TABLE t (id INTEGER)")
        con.execute("INSERT INTO t VALUES (1)")
        con.commit()
    finally:
        con.close()
    analysis = analyze_sqlite(db)
    table = next(t for t in analysis.tables if t.name == "t")
    assert table.row_count == 1
    assert table.columns[0].name == "id"
    assert analysis.summary["table_count"] == 1
    assert analysis.wal["exists"] is False


def _wal_evidence(tmp_path: pathlib.Path) -> pathlib.Path:
    """A WAL-mode database copied with the sidecars an acquisition takes.

    Android has run SQLite in WAL mode by default for years, so a messaging or
    browser database arrives with ``-wal`` and ``-shm`` beside it. Reading the
    copy read-write lets SQLite checkpoint the log into the main file and then
    delete the sidecars, which changes the bytes the case recorded.
    """
    live = tmp_path / "live"
    live.mkdir()
    db = live / "app.db"
    con = sqlite3.connect(db)
    try:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("CREATE TABLE messages (body TEXT)")
        con.executemany("INSERT INTO messages VALUES (?)", [(f"m{i}",) for i in range(50)])
        con.commit()
        evidence_dir = tmp_path / "case" / "evidence"
        evidence_dir.mkdir(parents=True)
        for suffix in ("", "-wal", "-shm"):
            sidecar = pathlib.Path(str(db) + suffix)
            if sidecar.exists():
                shutil.copy2(sidecar, evidence_dir / (db.name + suffix))
    finally:
        con.close()
    return tmp_path / "case" / "evidence" / "app.db"


def test_analyzing_evidence_leaves_its_bytes_and_sidecars_alone(tmp_path: pathlib.Path) -> None:
    """The analysis command must not modify the evidence it was pointed at."""
    evidence = _wal_evidence(tmp_path)
    before = sha256_file(evidence)
    sidecars = sorted(path.name for path in evidence.parent.iterdir())

    analysis = analyze_sqlite(evidence)

    assert [table.name for table in analysis.tables] == ["messages"]
    assert sha256_file(evidence) == before
    assert sorted(path.name for path in evidence.parent.iterdir()) == sidecars


def _checkpointed_wal_database(directory: pathlib.Path) -> pathlib.Path:
    """A WAL-mode database whose log SQLite already checkpointed and removed.

    This is what a cleanly paused app leaves behind, and what an acquisition
    copies when it takes only the database file.
    """
    db = directory / "app.db"
    con = sqlite3.connect(db)
    try:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("CREATE TABLE t (id INTEGER)")
        con.execute("INSERT INTO t VALUES (1)")
        con.commit()
    finally:
        con.close()
    return db


def test_reading_a_checkpointed_wal_database_creates_nothing_beside_it(
    tmp_path: pathlib.Path,
) -> None:
    """A ``mode=ro`` open still writes ``-wal`` and ``-shm`` beside the evidence.

    SQLite creates both for a database whose header says WAL, because it needs
    the log index — so the read left two files in a directory the case recorded
    as holding one, even though the database's own bytes were untouched.
    """
    evidence = _checkpointed_wal_database(tmp_path)
    before = sha256_file(evidence)

    analysis = analyze_sqlite(evidence)

    assert next(table for table in analysis.tables if table.name == "t").row_count == 1
    assert sha256_file(evidence) == before
    assert sorted(path.name for path in evidence.parent.iterdir()) == ["app.db"]


def test_a_wal_without_its_shm_is_still_read_and_creates_nothing(
    tmp_path: pathlib.Path,
) -> None:
    """Rows that live only in the ``-wal`` must survive a read that adds no files.

    An acquisition that copied the log but not the log index gives a database
    whose committed rows are outside the main file. Reading it must report those
    rows, and must not answer by creating the missing index on the evidence.
    """
    live = tmp_path / "live"
    live.mkdir()
    db = live / "app.db"
    con = sqlite3.connect(db)
    try:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("CREATE TABLE messages (body TEXT)")
        con.executemany("INSERT INTO messages VALUES (?)", [(f"m{i}",) for i in range(50)])
        con.commit()
        evidence_dir = tmp_path / "evidence"
        evidence_dir.mkdir()
        for suffix in ("", "-wal"):
            shutil.copy2(pathlib.Path(str(db) + suffix), evidence_dir / (db.name + suffix))
    finally:
        con.close()

    evidence = tmp_path / "evidence" / "app.db"
    before = sha256_file(evidence)
    recorded = sorted(path.name for path in evidence.parent.iterdir())

    analysis = analyze_sqlite(evidence)

    assert next(t for t in analysis.tables if t.name == "messages").row_count == 50
    assert sha256_file(evidence) == before
    assert sorted(path.name for path in evidence.parent.iterdir()) == recorded


def _database_with_tables(path: pathlib.Path, count: int) -> pathlib.Path:
    con = sqlite3.connect(str(path))
    try:
        for index in range(count):
            con.execute(f"CREATE TABLE t{index} (id INTEGER)")
        con.commit()
    finally:
        con.close()
    return path


def test_a_capped_table_list_reports_truncated(tmp_path: pathlib.Path) -> None:
    """A 205-table database must not read as a 200-table one.

    The read is capped with ``LIMIT max_tables * 4`` and the summary reported
    ``table_count: len(tables)``, so everything past the cap was
    indistinguishable from a table that does not exist.
    """
    db = _database_with_tables(tmp_path / "many.db", 205)

    analysis = analyze_sqlite(db, max_tables=200)

    assert len(analysis.tables) == 200
    assert analysis.summary["truncated"] is True
    assert analysis.summary["hidden_count"] == 5


def test_a_small_database_is_not_reported_as_truncated(tmp_path: pathlib.Path) -> None:
    db = _database_with_tables(tmp_path / "small.db", 3)

    analysis = analyze_sqlite(db)

    assert analysis.summary["truncated"] is False
    assert analysis.summary["hidden_count"] == 0
    assert analysis.summary["table_count"] == 3
