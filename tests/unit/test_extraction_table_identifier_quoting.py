"""A table name read from a device database is an identifier, not SQL.

Both extraction helpers interpolated the name into ``PRAGMA table_info(...)``
with no quoting, so a table named ``x"; DROP TABLE messages; --`` closed the
parenthesis and ran as a statement. They now go through the shared
``quote_identifier``. Neither helper has a production caller today, which is
why the control is pinned here rather than at a call site.
"""

from __future__ import annotations

import pathlib
import sqlite3

import pytest

from dfs.modules.extraction._browser_common import _table_columns as browser_table_columns
from dfs.modules.extraction.messaging import _table_columns as messaging_table_columns

_HELPERS = (browser_table_columns, messaging_table_columns)

#: Closes the pragma call and appends a statement. SQLite accepts the name when
#: it is quoted, which is what the fixture needs.
_HOSTILE_NAME = 'x" ; DROP TABLE messages; --'


def _database(path: pathlib.Path) -> sqlite3.Connection:
    """Open a database whose schema holds one ordinary and one hostile table."""
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE messages (body TEXT, timestamp INTEGER)")
    con.execute('CREATE TABLE "x"" ; DROP TABLE messages; --" (secret TEXT)')
    con.commit()
    return con


@pytest.mark.parametrize("table_columns", _HELPERS)
def test_an_ordinary_table_name_still_returns_its_columns(
    table_columns, tmp_path: pathlib.Path
) -> None:
    con = _database(tmp_path / "evidence.db")
    try:
        assert table_columns(con, "messages") == {"body", "timestamp"}
    finally:
        con.close()


@pytest.mark.parametrize("table_columns", _HELPERS)
def test_a_hostile_table_name_is_read_as_a_name_and_never_executed(
    table_columns, tmp_path: pathlib.Path
) -> None:
    con = _database(tmp_path / "evidence.db")
    try:
        try:
            columns = table_columns(con, _HOSTILE_NAME)
        except sqlite3.Error:
            # Refusing the name is an acceptable answer; executing it is not.
            columns = None
        if columns is not None:
            assert columns == {"secret"}

        remaining = {
            row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert "messages" in remaining, "the table name was executed as SQL"
    finally:
        con.close()


@pytest.mark.parametrize("table_columns", _HELPERS)
def test_a_nul_byte_in_a_table_name_is_refused(table_columns, tmp_path: pathlib.Path) -> None:
    con = _database(tmp_path / "evidence.db")
    try:
        with pytest.raises(ValueError, match="NUL"):
            table_columns(con, "bad\x00name")
    finally:
        con.close()
