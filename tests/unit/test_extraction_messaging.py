import pathlib
import sqlite3

from dfs.modules.extraction.messaging import _parse_signal_db, _parse_telegram_cache


def test_parse_telegram_cache_messages_v2(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "cache4.db"
    con = sqlite3.connect(str(db))
    try:
        con.execute(
            "CREATE TABLE messages_v2 (uid INTEGER, mid INTEGER, date INTEGER, out INTEGER, data BLOB)"
        )
        con.execute("INSERT INTO messages_v2 VALUES (1, 2, 3, 1, X'0102')")
        con.commit()
    finally:
        con.close()
    rows = _parse_telegram_cache(db, 10)
    assert rows[0].uid == 1
    assert rows[0].data_b64 is not None


def test_a_missing_telegram_column_is_reported_on_the_row(tmp_path: pathlib.Path) -> None:
    """A cache4.db without `data` must not look like messages with no payload.

    The ladder's second rung selects ``NULL as data``; the row now says which
    column it could not read, so an empty payload field is distinguishable from
    an unreadable one.
    """
    db = tmp_path / "cache4-no-data.db"
    con = sqlite3.connect(str(db))
    try:
        con.execute(
            "CREATE TABLE messages_v2 (uid INTEGER, mid INTEGER, date INTEGER, out INTEGER)"
        )
        con.execute("INSERT INTO messages_v2 VALUES (1, 2, 3, 1)")
        con.commit()
    finally:
        con.close()

    rows = _parse_telegram_cache(db, 10)

    assert [row.uid for row in rows] == [1]
    assert rows[0].data_b64 is None
    assert rows[0].missing_columns == ("data",)


def test_a_missing_signal_column_is_reported_on_the_row(tmp_path: pathlib.Path) -> None:
    """A `sms` table without `thread_id` reports it instead of a NULL thread."""
    db = tmp_path / "signal.db"
    con = sqlite3.connect(str(db))
    try:
        con.execute("CREATE TABLE sms (date INTEGER, body TEXT)")
        con.execute("INSERT INTO sms VALUES (9, 'hello')")
        con.commit()
    finally:
        con.close()

    rows = _parse_signal_db(db, 10)

    assert [row.body for row in rows] == ["hello"]
    assert rows[0].thread_id is None
    assert rows[0].missing_columns == ("thread_id",)


def test_a_complete_telegram_schema_reports_no_missing_column(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "cache4-complete.db"
    con = sqlite3.connect(str(db))
    try:
        con.execute(
            "CREATE TABLE messages_v2 (uid INTEGER, mid INTEGER, date INTEGER, out INTEGER, data BLOB)"
        )
        con.execute("INSERT INTO messages_v2 VALUES (1, 2, 3, 0, NULL)")
        con.commit()
    finally:
        con.close()

    rows = _parse_telegram_cache(db, 10)

    assert rows[0].missing_columns == ()
    assert rows[0].data_b64 is None
