from __future__ import annotations

import json
import pathlib
import sqlite3
from typing import Any

from dfs.core.logging import get_logger
from dfs.core.sqlite_io import open_evidence_db
from dfs.modules.extraction._browser_models import (
    BrowserBookmarkEntry,
    BrowserHistoryEntry,
    BrowserLoginEntry,
)

log = get_logger()

#: Schema ladders, most complete first. The selected names travel with the rows
#: so a column the query could not read is reported instead of passing for a
#: stored NULL.
_HISTORY_QUERIES: tuple[tuple[tuple[str, ...], str], ...] = (
    (
        ("url", "title", "last_visit_date", "visit_count"),
        "SELECT url, title, last_visit_date, visit_count FROM moz_places ORDER BY last_visit_date DESC LIMIT ?",
    ),
    (
        ("url", "title", "last_visit_date"),
        "SELECT url, title, last_visit_date, NULL as visit_count FROM moz_places ORDER BY last_visit_date DESC LIMIT ?",
    ),
    (
        ("url", "last_visit_date"),
        "SELECT url, NULL as title, last_visit_date, NULL as visit_count FROM moz_places ORDER BY last_visit_date DESC LIMIT ?",
    ),
)
_BOOKMARK_QUERIES: tuple[tuple[tuple[str, ...], str], ...] = (
    (
        ("url", "title", "dateAdded"),
        "SELECT p.url, b.title, b.dateAdded FROM moz_bookmarks b JOIN moz_places p ON b.fk = p.id WHERE p.url IS NOT NULL ORDER BY b.dateAdded DESC LIMIT ?",
    ),
    (
        ("url", "title"),
        "SELECT p.url, b.title, NULL as dateAdded FROM moz_bookmarks b JOIN moz_places p ON b.fk = p.id WHERE p.url IS NOT NULL ORDER BY b.rowid DESC LIMIT ?",
    ),
    (
        ("url",),
        "SELECT p.url, NULL as title, NULL as dateAdded FROM moz_bookmarks b JOIN moz_places p ON b.fk = p.id WHERE p.url IS NOT NULL ORDER BY b.rowid DESC LIMIT ?",
    ),
)


def _run_ladder(
    con: sqlite3.Connection,
    ladder: tuple[tuple[tuple[str, ...], str], ...],
    limit: int,
) -> tuple[list[tuple[Any, ...]], tuple[str, ...]]:
    """Run the first query of a schema ladder the database accepts."""
    every = ladder[0][0]
    for selected, sql in ladder:
        try:
            cur = con.execute(sql, (limit,))
        except sqlite3.Error:
            continue
        return cur.fetchall(), tuple(name for name in every if name not in selected)
    return [], ()


def _parse_firefox_places_history(db_path: pathlib.Path, limit: int) -> list[BrowserHistoryEntry]:
    con = open_evidence_db(db_path)
    try:
        cur = con.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='moz_places'")
        if cur.fetchone() is None:
            return []
        rows, missing = _run_ladder(con, _HISTORY_QUERIES, limit)
        if missing:
            log.warning(
                "firefox_history_columns_unavailable",
                columns=list(missing),
                database=str(db_path),
            )
        out: list[BrowserHistoryEntry] = []
        for url, title, lvt, vc in rows:
            out.append(
                BrowserHistoryEntry(
                    url=str(url),
                    title=title,
                    last_visit_time_raw=int(lvt) if lvt is not None else None,
                    visit_count=int(vc) if vc is not None else None,
                    missing_columns=missing,
                )
            )
        return out
    finally:
        con.close()


def _parse_firefox_places_bookmarks(
    db_path: pathlib.Path, limit: int
) -> list[BrowserBookmarkEntry]:
    con = open_evidence_db(db_path)
    try:
        cur = con.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='moz_bookmarks'")
        if cur.fetchone() is None:
            return []
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='moz_places'")
        if cur.fetchone() is None:
            return []
        rows, missing = _run_ladder(con, _BOOKMARK_QUERIES, limit)
        if missing:
            log.warning(
                "firefox_bookmarks_columns_unavailable",
                columns=list(missing),
                database=str(db_path),
            )
        out: list[BrowserBookmarkEntry] = []
        for url, title, added in rows:
            out.append(
                BrowserBookmarkEntry(
                    url=str(url),
                    title=title,
                    folder=None,
                    date_added_raw=int(added) if added is not None else None,
                    missing_columns=missing,
                )
            )
        return out
    finally:
        con.close()


def _parse_firefox_logins(path: pathlib.Path, limit: int) -> list[BrowserLoginEntry]:
    raw = json.loads(path.read_text(encoding="utf-8", errors="ignore") or "{}")
    items = raw.get("logins") or []
    out: list[BrowserLoginEntry] = []
    for it in items[:limit] if isinstance(items, list) else []:
        if not isinstance(it, dict):
            continue
        out.append(
            BrowserLoginEntry(
                origin_url=it.get("hostname") or it.get("formSubmitURL"),
                username=it.get("username") or it.get("encryptedUsername"),
                password_value=None,
                password_encrypted_b64=it.get("encryptedPassword"),
            )
        )
    return out
