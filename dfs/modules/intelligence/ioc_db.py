from __future__ import annotations

import dataclasses
import json
import pathlib
import sqlite3
import time
from collections.abc import Iterable
from typing import Any

from dfs.core.exceptions import IntelligenceError
from dfs.core.http import http_get, http_get_json
from dfs.core.secrets import load_secrets
from dfs.modules.intelligence.ioc import (
    IocMatch,
    detect_iocs,
    load_stix_indicators_from_url,
    load_taxii_indicators,
    parse_feed_timestamp,
)

#: ``first_seen_source`` values: which clock the timestamp came from. A feed's own
#: creation time and this run's import time are different facts, and an examiner
#: dates an indicator by the first of them.
FIRST_SEEN_FROM_FEED = "feed"
FIRST_SEEN_FROM_IMPORT = "import"
#: A row written before the column existed: the timestamp is there, the clock was
#: never recorded, and calling it ``import`` would re-tell a story nobody wrote.
FIRST_SEEN_SOURCE_UNKNOWN = "unknown"


@dataclasses.dataclass(frozen=True)
class IocRecord:
    ioc: str
    kind: str
    source: str
    #: Epoch seconds for the sighting, dated by the feed when the payload carried
    #: a timestamp and by this run otherwise.
    first_seen: float
    #: ``feed``, ``import`` or ``unknown`` — see the constants above.
    first_seen_source: str = FIRST_SEEN_FROM_IMPORT


def init_db(path: pathlib.Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path))
    try:
        con.execute(
            "CREATE TABLE IF NOT EXISTS iocs (ioc TEXT PRIMARY KEY, kind TEXT, source TEXT, "
            f"first_seen REAL, first_seen_source TEXT NOT NULL "
            f"DEFAULT '{FIRST_SEEN_SOURCE_UNKNOWN}')"
        )
        _add_first_seen_source_column(con)
        con.execute(
            "CREATE TABLE IF NOT EXISTS ioc_feed_sync (feed_name TEXT PRIMARY KEY, feed_type TEXT NOT NULL, last_success REAL, last_error TEXT, last_count INTEGER NOT NULL DEFAULT 0)"
        )
        con.commit()
    finally:
        con.close()


def add_iocs(
    path: pathlib.Path, records: list[IocRecord], *, con: sqlite3.Connection | None = None
) -> int:
    """Insert or update ``records`` in the IOC database; return how many were seen.

    ``con`` is for a caller that already has the database open — the feed sync
    writes through one connection for the whole run. A second connection inside
    the same run waited five seconds on the first connection's uncommitted feed
    state and recorded the feed as ``database is locked``, so the sync owns the
    transaction and commits once per feed when it passes its connection here.
    """
    owns_connection = con is None
    if con is None:
        init_db(path)
        con = sqlite3.connect(str(path))
    try:
        cur = con.cursor()
        n = 0
        for r in records:
            # An UPSERT, not INSERT OR REPLACE: replacing the row deleted the
            # earliest first_seen and wrote the feed's sync time in its place, so
            # the field recorded when Dfs ran rather than when the indicator was
            # first observed.
            # The kept timestamp takes its provenance with it: a row that keeps
            # the feed's earlier sighting must not keep saying ``import``.
            cur.execute(
                "INSERT INTO iocs(ioc, kind, source, first_seen, first_seen_source) "
                "VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(ioc) DO UPDATE SET "
                "kind=excluded.kind, "
                "source=excluded.source, "
                "first_seen_source=CASE "
                "WHEN excluded.first_seen < iocs.first_seen THEN excluded.first_seen_source "
                "ELSE iocs.first_seen_source END, "
                "first_seen=MIN(iocs.first_seen, excluded.first_seen)",
                (r.ioc, r.kind, r.source, float(r.first_seen), r.first_seen_source),
            )
            n += 1
        if owns_connection:
            con.commit()
        return n
    finally:
        if owns_connection:
            con.close()


def _add_first_seen_source_column(con: sqlite3.Connection) -> None:
    """Add the provenance column to a database written before it existed."""
    columns = {row[1] for row in con.execute("PRAGMA table_info(iocs)").fetchall()}
    if "first_seen_source" in columns:
        return
    con.execute(
        "ALTER TABLE iocs ADD COLUMN first_seen_source TEXT NOT NULL "
        f"DEFAULT '{FIRST_SEEN_SOURCE_UNKNOWN}'"
    )


def feed_records(matches: Iterable[IocMatch], *, source: str) -> list[IocRecord]:
    """Date payload matches by the payload's own timestamp when it carried one.

    A feed that says when its indicator was created is believed; one that says
    nothing falls back to this run's clock, and ``first_seen_source`` records
    which of the two the row holds.
    """
    out: list[IocRecord] = []
    for match in matches:
        observed = match.feed_timestamp
        out.append(
            IocRecord(
                ioc=match.ioc,
                kind=match.kind,
                source=source,
                first_seen=observed if observed is not None else now(),
                first_seen_source=(
                    FIRST_SEEN_FROM_FEED if observed is not None else FIRST_SEEN_FROM_IMPORT
                ),
            )
        )
    return out


def list_iocs(path: pathlib.Path, limit: int = 200) -> list[IocRecord]:
    init_db(path)
    con = sqlite3.connect(str(path))
    try:
        cur = con.cursor()
        cur.execute(
            "SELECT ioc, kind, source, first_seen, first_seen_source FROM iocs "
            "ORDER BY first_seen DESC LIMIT ?",
            (limit,),
        )
        return [
            IocRecord(
                ioc=ioc,
                kind=kind,
                source=source,
                first_seen=float(first_seen),
                first_seen_source=str(first_seen_source),
            )
            for ioc, kind, source, first_seen, first_seen_source in cur.fetchall()
        ]
    finally:
        con.close()


def sync_ioc_feeds(
    path: pathlib.Path,
    feeds: list[dict[str, Any]],
    *,
    force: bool = False,
    min_refresh_seconds: int = 6 * 3600,
    deadline_s: float | None = None,
) -> dict[str, Any]:
    """Sync every feed into ``path``.

    ``deadline_s`` is the ceiling for each feed's HTTP exchange; ``None`` keeps
    the HTTP layer's own limit, and a feed on a slow link raises it.
    """
    init_db(path)
    results: list[dict[str, Any]] = []
    total_added = 0
    con = sqlite3.connect(str(path))
    try:
        for feed in feeds:
            name = str(feed.get("name") or f"feed-{len(results) + 1}")
            feed_type = str(feed.get("type") or "stix_url")
            state = _feed_state(con, name)
            if (
                not force
                and state.get("last_success")
                and (now() - float(state["last_success"])) < min_refresh_seconds
            ):
                results.append(
                    {
                        "name": name,
                        "feed_type": feed_type,
                        "status": "skipped",
                        "reason": "fresh",
                        "added": 0,
                    }
                )
                continue
            try:
                records = list(_load_feed_records(feed, deadline_s=deadline_s))
                added = add_iocs(path, records, con=con)
                _write_feed_state(
                    con,
                    name=name,
                    feed_type=feed_type,
                    last_success=now(),
                    last_error=None,
                    last_count=added,
                )
                # Commit per feed: the state write is part of the same transaction
                # as that feed's indicators, and leaving it open blocked every
                # later feed's write on this connection.
                con.commit()
                results.append(
                    {"name": name, "feed_type": feed_type, "status": "updated", "added": added}
                )
                total_added += added
            except Exception as exc:
                # Drop this feed's partial writes, then record why it failed: a
                # half-written feed is not a synced one.
                con.rollback()
                _write_feed_state(
                    con,
                    name=name,
                    feed_type=feed_type,
                    last_success=state.get("last_success"),
                    last_error=str(exc),
                    last_count=0,
                )
                con.commit()
                results.append(
                    {
                        "name": name,
                        "feed_type": feed_type,
                        "status": "error",
                        "added": 0,
                        "error": str(exc),
                    }
                )
        con.commit()
    finally:
        con.close()
    return {"db": str(path), "feeds": results, "total_added": total_added}


def load_feed_config(path: pathlib.Path) -> list[dict[str, Any]]:
    parsed = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(parsed, list):
        return [item for item in parsed if isinstance(item, dict)]
    if isinstance(parsed, dict) and isinstance(parsed.get("feeds"), list):
        return [item for item in parsed["feeds"] if isinstance(item, dict)]
    raise ValueError("Feed config must be a JSON array or object with a feeds array")


def _feed_state(con: sqlite3.Connection, name: str) -> dict[str, Any]:
    row = con.execute(
        "SELECT feed_name, feed_type, last_success, last_error, last_count FROM ioc_feed_sync WHERE feed_name=?",
        (name,),
    ).fetchone()
    if row is None:
        return {}
    return {
        "feed_name": row[0],
        "feed_type": row[1],
        "last_success": row[2],
        "last_error": row[3],
        "last_count": row[4],
    }


def _write_feed_state(
    con: sqlite3.Connection,
    *,
    name: str,
    feed_type: str,
    last_success: float | None,
    last_error: str | None,
    last_count: int,
) -> None:
    con.execute(
        "INSERT OR REPLACE INTO ioc_feed_sync(feed_name, feed_type, last_success, last_error, last_count) VALUES (?, ?, ?, ?, ?)",
        (name, feed_type, last_success, last_error, int(last_count)),
    )


def _load_feed_records(
    feed: dict[str, Any], *, deadline_s: float | None = None
) -> Iterable[IocRecord]:
    feed_type = str(feed.get("type") or "stix_url")
    if feed_type == "stix_url":
        source = str(feed["url"])
        errors: list[str] = []
        items = load_stix_indicators_from_url(source, errors=errors, deadline_s=deadline_s)
        if errors:
            # A body that is not a STIX bundle is a failed read. Carrying it as
            # "zero indicators" is what let a parse failure read as an empty feed.
            raise IntelligenceError(errors[0])
        return feed_records(items, source=source)
    if feed_type == "taxii":
        source = str(feed["api_root_url"])
        errors = []
        items = load_taxii_indicators(
            source,
            collection_id=feed.get("collection_id"),
            added_after=feed.get("added_after"),
            token=feed.get("token"),
            username=feed.get("username"),
            password=feed.get("password"),
            limit=int(feed.get("limit") or 2000),
            errors=errors,
            deadline_s=deadline_s,
        )
        if errors:
            raise IntelligenceError(errors[0])
        return feed_records(items, source=source)
    if feed_type == "otx":
        return _load_otx_records(feed, deadline_s=deadline_s)
    if feed_type == "raw_url":
        source = str(feed["url"])
        raw = http_get(
            source, timeout_s=20.0, max_attempts=4, cache_ttl_s=10 * 60, deadline_s=deadline_s
        ).decode("utf-8", errors="ignore")
        # A text body carries no timestamp, so ``first_seen`` is this run's clock
        # and the record says so rather than presenting it as a sighting.
        return [
            IocRecord(ioc=item.ioc, kind=item.kind, source=source, first_seen=now())
            for item in detect_iocs(raw, location=source)
        ]
    raise ValueError(f"Unsupported feed type: {feed_type}")


def _load_otx_records(feed: dict[str, Any], *, deadline_s: float | None = None) -> list[IocRecord]:
    api_key = str(feed.get("api_key") or load_secrets().OTX_API_KEY or "").strip()
    if not api_key:
        raise ValueError("OTX feed requires api_key or OTX_API_KEY")
    url = str(feed.get("url") or "https://otx.alienvault.com/api/v1/pulses/subscribed?limit=50")
    payload = http_get_json(
        url,
        headers={"X-OTX-API-KEY": api_key},
        timeout_s=20.0,
        max_attempts=4,
        cache_ttl_s=10 * 60,
        deadline_s=deadline_s,
    )
    results = payload.get("results") if isinstance(payload, dict) else None
    out: list[IocRecord] = []
    for pulse in results or []:
        indicators = pulse.get("indicators") if isinstance(pulse, dict) else None
        if not isinstance(indicators, list):
            continue
        # A pulse carries when it was created and last modified; the import time
        # is a fact about this run, not about the indicator.
        pulse_seen = parse_feed_timestamp(pulse.get("created")) or parse_feed_timestamp(
            pulse.get("modified")
        )
        for indicator in indicators:
            if not isinstance(indicator, dict):
                continue
            value = str(indicator.get("indicator") or "").strip()
            kind = str(indicator.get("type") or "unknown").strip().lower()
            if value:
                observed = parse_feed_timestamp(indicator.get("created")) or pulse_seen
                out.append(
                    IocRecord(
                        ioc=value,
                        kind=kind,
                        source=url,
                        first_seen=observed if observed is not None else now(),
                        first_seen_source=(
                            FIRST_SEEN_FROM_FEED if observed is not None else FIRST_SEEN_FROM_IMPORT
                        ),
                    )
                )
    return out


def now() -> float:
    return time.time()
