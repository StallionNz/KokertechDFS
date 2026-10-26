import pathlib
import shutil
import sqlite3

import pytest
from click.testing import CliRunner

from dfs.core.hashing import sha256_file
from dfs.modules.forensics import sqlite_analyzer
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
    # Structure without a scan: an unanalysed database has no recorded count,
    # and zero would be a claim the analyzer never made.
    assert table.row_count is None
    assert table.row_count_source == "not computed"
    assert table.columns[0].name == "id"
    assert analysis.summary["table_count"] == 1
    assert analysis.wal["exists"] is False
    assert analysis.integrity_check is None
    assert analysis.integrity_check_status == "not run"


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

    analysis = analyze_sqlite(evidence, count_rows=True)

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

    analysis = analyze_sqlite(evidence, count_rows=True)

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


def test_the_cli_says_a_capped_table_list_is_truncated(tmp_path: pathlib.Path) -> None:
    """The console text must not print the visible count as the total.

    The JSON payload already carried ``truncated``; the line a human reads did
    not, so a 205-table database looked like a 200-table one.
    """
    from dfs_headless_cli import forensics as forensics_cli

    db = _database_with_tables(tmp_path / "cli-many.db", 205)
    result = CliRunner().invoke(forensics_cli.forensics, ["sqlite", str(db)])

    assert result.exit_code == 0, result.output
    assert "Table list truncated: showing 200 of 205 tables (5 omitted)" in result.output


def test_the_tui_message_says_a_capped_table_list_is_truncated(
    tmp_path: pathlib.Path,
) -> None:
    """The TUI panel's one-line answer is the table count, so it must say the cap."""
    from tests.unit.test_tui_callback import DummyApp, build_tui_callback

    db = _database_with_tables(tmp_path / "tui-many.db", 205)
    callback = build_tui_callback(DummyApp())

    result = callback("forensics.sqlite", {"path": str(db)})

    assert result is not None
    assert result["ok"] is True, result
    assert "showing 200 of 205" in result["message"]
    assert "5 omitted" in result["message"]


def test_the_default_analysis_runs_no_integrity_check_or_table_scan(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A 4 GB database must not be read whole for numbers that are displayed.

    ``PRAGMA integrity_check`` reads every page and ``SELECT COUNT(*)`` scans
    every table, so opening ``msgstore.db`` used to look like a hang. The
    default path must issue neither, and must still report the structure.
    """
    db = _database_with_tables(tmp_path / "default.db", 1)
    seen: list[str] = []
    real_open = sqlite_analyzer.open_evidence_db

    class Guarded:
        """A connection that records SQL and refuses the expensive reads."""

        def __init__(self, conn: sqlite3.Connection) -> None:
            self.__dict__["_conn"] = conn

        def __getattr__(self, name: str):
            return getattr(self.__dict__["_conn"], name)

        def __setattr__(self, name: str, value) -> None:
            setattr(self.__dict__["_conn"], name, value)

        def execute(self, sql: str, *args, **kwargs):
            seen.append(sql)
            if "integrity_check" in sql:
                raise AssertionError(f"the default analysis ran {sql}")
            # The per-table count is the one that scans; the sqlite_master count
            # is one indexed read and is allowed through.
            if 'COUNT(*) FROM "' in sql.upper():
                raise AssertionError(f"the default analysis ran {sql}")
            return self.__dict__["_conn"].execute(sql, *args, **kwargs)

    monkeypatch.setattr(sqlite_analyzer, "open_evidence_db", lambda path: Guarded(real_open(path)))

    analysis = analyze_sqlite(db)

    table = next(t for t in analysis.tables if t.name == "t0")
    assert [column.name for column in table.columns] == ["id"]
    assert table.row_count is None
    assert table.row_count_source == "not computed"
    assert analysis.integrity_check is None
    assert analysis.integrity_check_status == "not run"
    assert seen, "the guarded connection never saw a query"


def test_the_deep_check_still_reports_what_it_did(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "deep.db"
    con = sqlite3.connect(str(db))
    try:
        con.execute("CREATE TABLE t (id INTEGER)")
        con.execute("INSERT INTO t VALUES (1)")
        con.commit()
    finally:
        con.close()

    analysis = analyze_sqlite(db, deep=True, count_rows=True)

    assert analysis.integrity_check == "ok"
    assert analysis.integrity_check_status == "ok"
    table = next(t for t in analysis.tables if t.name == "t")
    assert table.row_count == 1
    assert table.row_count_source == "counted"


def test_row_counts_come_from_sqlite_stat1_when_it_has_them(tmp_path: pathlib.Path) -> None:
    """``ANALYZE`` records counts for free; the analyzer should use them."""
    db = tmp_path / "analysed.db"
    con = sqlite3.connect(str(db))
    try:
        con.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, body TEXT)")
        con.executemany("INSERT INTO t (body) VALUES (?)", [(f"b{i}",) for i in range(7)])
        con.commit()
        con.execute("ANALYZE")
        con.commit()
    finally:
        con.close()

    analysis = analyze_sqlite(db)

    table = next(t for t in analysis.tables if t.name == "t")
    assert table.row_count == 7
    assert table.row_count_source == "sqlite_stat1"
    # Reading the recorded number is not an integrity check.
    assert analysis.integrity_check_status == "not run"


def test_the_cli_reports_the_check_it_did_not_run(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``dfs forensics sqlite`` must say ``not run``, not imply a clean file."""
    from dfs_headless_cli import forensics as forensics_cli

    db = _database_with_tables(tmp_path / "cli.db", 1)
    result = CliRunner().invoke(forensics_cli.forensics, ["sqlite", str(db)])

    assert result.exit_code == 0, result.output
    assert "Integrity check: not run (pass --deep)" in result.output
    assert '"integrity_check_status": "not run"' in result.output


def test_the_deep_flag_reaches_the_analyzer(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from dfs_headless_cli import forensics as forensics_cli

    db = _database_with_tables(tmp_path / "deep-cli.db", 1)
    calls: list[dict[str, object]] = []

    def fake(path, **kwargs):
        calls.append(kwargs)
        return analyze_sqlite(path)

    monkeypatch.setattr(forensics_cli, "analyze_sqlite", fake)

    result = CliRunner().invoke(forensics_cli.forensics, ["sqlite", str(db), "--deep"])

    assert result.exit_code == 0, result.output
    assert calls == [{"deep": True, "count_rows": True}]
