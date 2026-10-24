import pathlib
import sqlite3

from dfs.modules.extraction.sms import _parse_mmssms_db


def test_parse_mmssms_db(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "mmssms.db"
    con = sqlite3.connect(str(db))
    try:
        con.execute("CREATE TABLE sms (address TEXT, body TEXT, date INTEGER, type INTEGER)")
        con.execute(
            "INSERT INTO sms(address, body, date, type) VALUES (?, ?, ?, ?)", ("+123", "hi", 10, 1)
        )
        con.execute(
            "INSERT INTO sms(address, body, date, type) VALUES (?, ?, ?, ?)", ("+456", "yo", 20, 2)
        )
        con.commit()
    finally:
        con.close()
    msgs = _parse_mmssms_db(db, limit=10)
    assert msgs[0].address == "+456"
    assert msgs[0].body == "yo"
    assert msgs[0].missing_columns == ()


def test_a_missing_column_is_reported_not_rendered_as_null(tmp_path: pathlib.Path) -> None:
    """A database without `type` must not look like messages whose type is NULL."""
    db = tmp_path / "mmssms-no-type.db"
    con = sqlite3.connect(str(db))
    try:
        con.execute("CREATE TABLE sms (address TEXT, body TEXT, date INTEGER)")
        con.execute("INSERT INTO sms(address, body, date) VALUES ('+123', 'hi', 10)")
        con.commit()
    finally:
        con.close()

    msgs = _parse_mmssms_db(db, limit=10)

    assert msgs[0].msg_type is None
    assert msgs[0].missing_columns == ("type",)
