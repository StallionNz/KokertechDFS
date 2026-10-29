from __future__ import annotations

import dataclasses
import pathlib
import sqlite3
from typing import Any

from dfs.core.sqlite_io import open_evidence_db, quote_identifier

_SQLITE_HEADER = b"SQLite format 3\x00"

#: What the header's write-format version says the file was written with: 1 for
#: the rollback journal (``delete``, ``truncate``, ``persist`` and ``off`` all
#: record it) and 2 for WAL. Any other value is unknown, and is reported as such.
_HEADER_JOURNAL_MODES = {1: "rollback", 2: "wal"}


@dataclasses.dataclass(frozen=True)
class ColumnInfo:
    name: str
    declared_type: str | None
    not_null: bool
    default_value: str | None
    primary_key: bool


@dataclasses.dataclass(frozen=True)
class TableInfo:
    name: str
    row_count: int | None
    schema_sql: str | None
    columns: list[ColumnInfo] = dataclasses.field(default_factory=list)
    sample_rows: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    timestamp_columns: list[str] = dataclasses.field(default_factory=list)
    index_names: list[str] = dataclasses.field(default_factory=list)
    #: Where ``row_count`` came from: ``sqlite_stat1`` (a number ``ANALYZE``
    #: recorded), ``counted`` (the caller asked for an exact ``COUNT(*)``), or
    #: ``not computed`` — which is not zero, and must not render as one.
    row_count_source: str = "not computed"


@dataclasses.dataclass(frozen=True)
class DatabaseObject:
    name: str
    object_type: str
    table_name: str | None
    sql: str | None


@dataclasses.dataclass(frozen=True)
class SqliteAnalysis:
    path: str
    tables: list[TableInfo]
    objects: list[DatabaseObject] = dataclasses.field(default_factory=list)
    pragma: dict[str, Any] = dataclasses.field(default_factory=dict)
    wal: dict[str, Any] = dataclasses.field(default_factory=dict)
    rollback_journal: dict[str, Any] = dataclasses.field(default_factory=dict)
    summary: dict[str, Any] = dataclasses.field(default_factory=dict)
    file_size_bytes: int = 0
    integrity_check: str | None = None
    #: ``ok`` / ``failed`` when the deep check ran, else ``not run``. Separate
    #: from ``integrity_check`` so a skipped check cannot read as a pass.
    integrity_check_status: str = "not run"


def analyze_sqlite(
    path: pathlib.Path,
    *,
    max_tables: int = 200,
    sample_rows: int = 3,
    count_rows: bool = False,
    deep: bool = False,
) -> SqliteAnalysis:
    """Return the structure of an evidence database without reading it whole.

    SQLite has no cheap exact row count, so ``SELECT COUNT(*)`` scans each
    table, and ``PRAGMA integrity_check`` reads every page of the file: on a
    4 GB ``msgstore.db`` the default analysis used to look like a hang for
    numbers that are only displayed. The default therefore reads no pages
    beyond the schema and the sample rows: row counts come from
    ``sqlite_stat1`` when ``ANALYZE`` recorded them (``row_count_source``) and
    are otherwise left as ``None``, and the integrity check is ``not run``.

    ``count_rows=True`` buys exact counts by scanning, and ``deep=True`` buys
    the whole-file integrity check; both are opt-in, and the CLI exposes them
    together as ``--deep``.
    """
    con = open_evidence_db(path)
    con.row_factory = sqlite3.Row
    table_limit = max(0, int(max_tables))
    try:
        rows = con.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name LIMIT ?",
            (max(table_limit, 1) * 4,),
        ).fetchall()
        objects = [
            DatabaseObject(
                name=str(row[1]),
                object_type=str(row[0]),
                table_name=str(row[2]) if row[2] is not None else None,
                sql=str(row[3]) if row[3] is not None else None,
            )
            for row in rows
            if row[1]
        ]
        # The object read is capped, so the table count cannot come from the
        # rows in hand: a 500-table database used to report ``table_count: 200``
        # with no way to tell the other 300 from tables that do not exist.
        table_objects = [item for item in objects if item.object_type == "table"]
        known_tables = _safe_scalar(
            con,
            "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'",
        )
        total_tables = known_tables if known_tables is not None else len(table_objects)
        tables: list[TableInfo] = []
        for item in table_objects[:table_limit]:
            columns = _columns_for_table(con, item.name)
            row_count, row_count_source = _row_count(con, item.name, count_rows=count_rows)
            tables.append(
                TableInfo(
                    name=item.name,
                    row_count=row_count,
                    row_count_source=row_count_source,
                    schema_sql=item.sql,
                    columns=columns,
                    sample_rows=_sample_rows(con, item.name, limit=sample_rows),
                    timestamp_columns=[
                        column.name
                        for column in columns
                        if any(
                            token in column.name.lower()
                            for token in (
                                "time",
                                "date",
                                "created",
                                "updated",
                                "modified",
                                "timestamp",
                                "last_",
                            )
                        )
                    ],
                    index_names=[
                        obj.name
                        for obj in objects
                        if obj.object_type == "index" and obj.table_name == item.name
                    ],
                )
            )
        hidden_count = max(total_tables - len(tables), 0)
        truncated = hidden_count > 0
        integrity_check: str | None = None
        integrity_status = "not run"
        if deep:
            integrity_check = _string_scalar(con, "PRAGMA integrity_check")
            integrity_status = "ok" if integrity_check == "ok" else "failed"
        wal_path = pathlib.Path(str(path) + "-wal")
        journal_path = pathlib.Path(str(path) + "-journal")
        return SqliteAnalysis(
            path=str(path),
            tables=tables,
            objects=objects,
            pragma=_pragma_summary(con, path=path),
            wal={
                "path": str(wal_path),
                "exists": wal_path.exists(),
                "size_bytes": wal_path.stat().st_size if wal_path.exists() else 0,
            },
            rollback_journal={
                "path": str(journal_path),
                "exists": journal_path.exists(),
                "size_bytes": journal_path.stat().st_size if journal_path.exists() else 0,
            },
            summary={
                "table_count": len(tables),
                "truncated": truncated,
                "hidden_count": hidden_count,
                "object_count": len(objects),
                "index_count": sum(1 for obj in objects if obj.object_type == "index"),
                "view_count": sum(1 for obj in objects if obj.object_type == "view"),
                "trigger_count": sum(1 for obj in objects if obj.object_type == "trigger"),
                "tables_with_timestamp_columns": [
                    table.name for table in tables if table.timestamp_columns
                ],
            },
            file_size_bytes=path.stat().st_size,
            integrity_check=integrity_check,
            integrity_check_status=integrity_status,
        )
    finally:
        con.close()


def _row_count(
    con: sqlite3.Connection, table_name: str, *, count_rows: bool
) -> tuple[int | None, str]:
    """Return the table's row count and where it came from.

    The default never scans: an exact count costs a full table read per table,
    and the number is display-only. ``ANALYZE``'s ``sqlite_stat1`` is free to
    read and close enough for that purpose; without it the count is unknown
    rather than zero.
    """
    if count_rows:
        value = _safe_scalar(
            con,
            f"SELECT COUNT(*) FROM {_quote_identifier(table_name)}",  # nosec B608
        )
        return value, "counted" if value is not None else "not computed"
    recorded = _stat1_row_count(con, table_name)
    if recorded is not None:
        return recorded, "sqlite_stat1"
    return None, "not computed"


def _stat1_row_count(con: sqlite3.Connection, table_name: str) -> int | None:
    """Return the row count ``ANALYZE`` recorded for *table_name*, if any.

    ``sqlite_stat1.stat`` opens with the table's row count for both the table's
    own row and each of its indexes, so the first number of any row for this
    table is the count. A database that was never analysed has no such table.
    """
    try:
        row = con.execute(
            "SELECT stat FROM sqlite_stat1 WHERE tbl = ? ORDER BY idx IS NOT NULL LIMIT 1",
            (table_name,),
        ).fetchone()
    except (sqlite3.OperationalError, sqlite3.DatabaseError):
        return None
    if row is None or row[0] is None:
        return None
    fields = str(row[0]).split()
    if not fields:
        return None
    try:
        return int(fields[0])
    except ValueError:
        return None


def _safe_scalar(con: sqlite3.Connection, sql: str) -> int | None:
    try:
        row = con.execute(sql).fetchone()
    except (sqlite3.OperationalError, sqlite3.DatabaseError):
        return None
    if row is None:
        return None
    value = row[0]
    return int(value) if isinstance(value, int) else None


def _string_scalar(con: sqlite3.Connection, sql: str) -> str | None:
    try:
        row = con.execute(sql).fetchone()
    except (sqlite3.OperationalError, sqlite3.DatabaseError):
        return None
    if row is None or row[0] is None:
        return None
    return str(row[0])


def _quote_identifier(name: str) -> str:
    """Local name for the shared quoter; callers here keep their call sites."""
    return quote_identifier(name)


def _columns_for_table(con: sqlite3.Connection, table_name: str) -> list[ColumnInfo]:
    try:
        rows = con.execute(f"PRAGMA table_info({_quote_identifier(table_name)})").fetchall()  # nosec B608
    except (sqlite3.OperationalError, sqlite3.DatabaseError):
        return []
    return [
        ColumnInfo(
            name=str(row[1]),
            declared_type=str(row[2]) if row[2] is not None else None,
            not_null=bool(row[3]),
            default_value=str(row[4]) if row[4] is not None else None,
            primary_key=bool(row[5]),
        )
        for row in rows
    ]


def _sample_rows(con: sqlite3.Connection, table_name: str, *, limit: int) -> list[dict[str, Any]]:
    try:
        row_limit = max(0, int(limit))
        rows = con.execute(
            f"SELECT * FROM {_quote_identifier(table_name)} LIMIT {row_limit}"  # nosec B608
        ).fetchall()
    except (sqlite3.OperationalError, sqlite3.DatabaseError):
        return []
    out: list[dict[str, Any]] = []
    for row in rows:
        item: dict[str, Any] = {}
        for key in row.keys():
            value = row[key]
            item[key] = value[:24].hex() if isinstance(value, bytes) else value
        out.append(item)
    return out


def _pragma_summary(con: sqlite3.Connection, *, path: pathlib.Path) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for key in [
        "page_size",
        "page_count",
        "freelist_count",
        "journal_mode",
        "auto_vacuum",
        "user_version",
        "application_id",
        "schema_version",
        "encoding",
    ]:
        summary[key] = _string_scalar(con, f"PRAGMA {key}")
    # `journal_mode` above is the connection's, not the file's, and the two differ
    # for a WAL database SQLite closed cleanly: it checkpointed and removed the
    # `-wal`, so the copy this analysis opened answers `delete` while the file's
    # own bytes still say WAL. `journal_mode_source` says which question was
    # answered, and the header's answer is reported beside it rather than instead
    # of it — neither is the other's fact.
    summary["journal_mode_source"] = "connection"
    summary.update(_header_journal_facts(path))
    return summary


def _header_journal_facts(path: pathlib.Path) -> dict[str, Any]:
    """Return the journal format the file header records, or ``None``s.

    Bytes 18 and 19 of the 100-byte header are the file format write version and
    read version. They survive a checkpoint, which is why a WAL file that has no
    ``-wal`` beside it is still identifiable as a WAL file, and why the header is
    read here rather than asked of a connection.

    A file shorter than a header, or one that does not start with the SQLite
    magic, has no answer: every field is ``None`` and nothing is guessed.
    """
    facts: dict[str, Any] = {
        "write_version": None,
        "read_version": None,
        "header_journal_mode": None,
    }
    try:
        with path.open("rb") as handle:
            header = handle.read(20)
    except OSError:
        return facts
    if len(header) < 20 or header[:16] != _SQLITE_HEADER:
        return facts
    facts["write_version"] = header[18]
    facts["read_version"] = header[19]
    facts["header_journal_mode"] = _HEADER_JOURNAL_MODES.get(header[18])
    return facts
