import json
import pathlib
import sqlite3
import types
from datetime import UTC, datetime, timezone

import pytest

from dfs.modules.intelligence.ioc_db import (
    IocRecord,
    add_iocs,
    list_iocs,
    load_feed_config,
    now,
    sync_ioc_feeds,
)

#: One indicator, created in February and last modified a week later. A feed's
#: snapshot is dated by ``created``, not by when this run imported it.
_STIX_BUNDLE = {
    "type": "bundle",
    "objects": [
        {
            "type": "indicator",
            "created": "2024-02-01T00:00:00.000Z",
            "modified": "2024-02-08T00:00:00.000Z",
            "pattern": "[domain-name:value = 'evil.example']",
        }
    ],
}


def test_ioc_db_roundtrip(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "iocs.db"
    add_iocs(db, [IocRecord(ioc="192.0.2.2", kind="ipv4", source="test", first_seen=now())])
    rows = list_iocs(db, limit=10)
    assert rows[0].ioc == "192.0.2.2"


def test_ioc_db_sync_supports_stix_and_freshness(monkeypatch, tmp_path: pathlib.Path) -> None:
    from dfs.modules.intelligence import ioc_db

    db = tmp_path / "iocs.db"
    monkeypatch.setattr(
        ioc_db,
        "load_stix_indicators_from_url",
        lambda url, **_kwargs: [
            type(
                "M",
                (),
                {"ioc": "192.0.2.3", "kind": "ipv4", "location": url, "feed_timestamp": None},
            )()
        ],
    )

    result = sync_ioc_feeds(
        db,
        [{"name": "demo", "type": "stix_url", "url": "https://example.test/feed.json"}],
        force=True,
    )
    assert result["total_added"] == 1
    skipped = sync_ioc_feeds(
        db,
        [{"name": "demo", "type": "stix_url", "url": "https://example.test/feed.json"}],
        force=False,
    )
    assert skipped["feeds"][0]["status"] == "skipped"


def test_feed_sync_keeps_the_earliest_first_seen(tmp_path: pathlib.Path) -> None:
    """Re-importing an indicator must not rewrite when it was first observed."""
    db = tmp_path / "iocs.db"
    add_iocs(
        db,
        [IocRecord(ioc="evil.example", kind="domain", source="feed", first_seen=1_700_000_000.0)],
    )
    add_iocs(
        db,
        [IocRecord(ioc="evil.example", kind="domain", source="feed", first_seen=1_700_500_000.0)],
    )

    rows = list_iocs(db, limit=10)

    assert [row.first_seen for row in rows] == [1_700_000_000.0]


def test_a_reimport_refreshes_kind_and_source_but_not_first_seen(tmp_path: pathlib.Path) -> None:
    """The newest payload still updates the labels; only the sighting stays put."""
    db = tmp_path / "iocs.db"
    add_iocs(
        db,
        [IocRecord(ioc="evil.example", kind="domain", source="feed-a", first_seen=1_700_000_000.0)],
    )
    add_iocs(
        db,
        [IocRecord(ioc="evil.example", kind="url", source="feed-b", first_seen=1_700_500_000.0)],
    )

    rows = list_iocs(db, limit=10)

    assert len(rows) == 1, rows
    assert rows[0].kind == "url"
    assert rows[0].source == "feed-b"
    assert rows[0].first_seen == 1_700_000_000.0


def test_otx_records_use_the_pulse_timestamp(monkeypatch, tmp_path: pathlib.Path) -> None:
    """The pulse says when it was created; the import time is not that."""
    from dfs.modules.intelligence import ioc_db

    db = tmp_path / "iocs.db"
    monkeypatch.setattr(
        ioc_db, "load_secrets", lambda: types.SimpleNamespace(OTX_API_KEY="secret-key")
    )
    monkeypatch.setattr(
        ioc_db,
        "http_get_json",
        lambda url, headers, **_kwargs: {
            "results": [
                {
                    "created": "2024-03-01T00:00:00Z",
                    "indicators": [{"indicator": "evil.example", "type": "domain"}],
                }
            ]
        },
    )

    sync_ioc_feeds(db, [{"name": "otx", "type": "otx"}], force=True)

    rows = list_iocs(db, limit=10)
    assert rows[0].first_seen == datetime(2024, 3, 1, tzinfo=UTC).timestamp()
    assert rows[0].first_seen_source == "feed"


def test_stix_records_use_the_indicator_timestamp(monkeypatch, tmp_path: pathlib.Path) -> None:
    """A STIX indicator says when it was created; the import time is a different fact."""
    from dfs.modules.intelligence import ioc as ioc_mod

    db = tmp_path / "iocs.db"
    body = json.dumps(_STIX_BUNDLE).encode("utf-8")
    monkeypatch.setattr(ioc_mod, "http_get", lambda *_a, **_k: body)

    sync_ioc_feeds(
        db,
        [{"name": "stix", "type": "stix_url", "url": "https://example.test/bundle.json"}],
        force=True,
    )

    rows = list_iocs(db, limit=10)
    assert [row.ioc for row in rows] == ["evil.example"]
    assert rows[0].first_seen == datetime(2024, 2, 1, tzinfo=UTC).timestamp()
    assert rows[0].first_seen_source == "feed"


def test_taxii_records_use_the_object_timestamp(monkeypatch, tmp_path: pathlib.Path) -> None:
    """A TAXII object carries the same STIX timestamps as a bundle."""
    from dfs.modules.intelligence import ioc as ioc_mod

    db = tmp_path / "iocs.db"
    body = json.dumps(_STIX_BUNDLE).encode("utf-8")
    monkeypatch.setattr(ioc_mod, "http_get_json", lambda *_a, **_k: {"collections": [{"id": "c1"}]})
    monkeypatch.setattr(ioc_mod, "http_get", lambda *_a, **_k: body)

    sync_ioc_feeds(
        db,
        [{"name": "taxii", "type": "taxii", "api_root_url": "https://taxii.example/api"}],
        force=True,
    )

    rows = list_iocs(db, limit=10)
    assert [row.ioc for row in rows] == ["evil.example"]
    assert rows[0].first_seen == datetime(2024, 2, 1, tzinfo=UTC).timestamp()
    assert rows[0].first_seen_source == "feed"


def test_a_payload_without_a_timestamp_is_marked_as_the_import_time(
    monkeypatch, tmp_path: pathlib.Path
) -> None:
    """No payload clock means the run's clock, and the row has to say so."""
    from dfs.modules.intelligence import ioc as ioc_mod

    db = tmp_path / "iocs.db"
    body = json.dumps(
        {
            "type": "bundle",
            "objects": [{"type": "indicator", "pattern": "[ipv4-addr:value = '192.0.2.9']"}],
        }
    ).encode("utf-8")
    monkeypatch.setattr(ioc_mod, "http_get", lambda *_a, **_k: body)
    before = now()

    sync_ioc_feeds(
        db,
        [{"name": "stix", "type": "stix_url", "url": "https://example.test/bundle.json"}],
        force=True,
    )

    rows = list_iocs(db, limit=10)
    assert [row.ioc for row in rows] == ["192.0.2.9"]
    assert rows[0].first_seen >= before
    assert rows[0].first_seen_source == "import"


def test_a_reimport_keeps_the_source_of_the_earlier_sighting(tmp_path: pathlib.Path) -> None:
    """The kept timestamp keeps its provenance too, or the row lies about the clock."""
    db = tmp_path / "iocs.db"
    add_iocs(
        db,
        [
            IocRecord(
                ioc="evil.example",
                kind="domain",
                source="feed",
                first_seen=1_700_000_000.0,
                first_seen_source="feed",
            )
        ],
    )
    add_iocs(
        db,
        [
            IocRecord(
                ioc="evil.example",
                kind="domain",
                source="feed",
                first_seen=1_700_500_000.0,
                first_seen_source="import",
            )
        ],
    )

    rows = list_iocs(db, limit=10)

    assert rows[0].first_seen == 1_700_000_000.0
    assert rows[0].first_seen_source == "feed"


def test_an_existing_database_gains_the_source_column(tmp_path: pathlib.Path) -> None:
    """A row written before the column existed says ``unknown``, not a guessed clock."""
    db = tmp_path / "iocs.db"
    con = sqlite3.connect(str(db))
    try:
        con.execute(
            "CREATE TABLE iocs (ioc TEXT PRIMARY KEY, kind TEXT, source TEXT, first_seen REAL)"
        )
        con.execute("INSERT INTO iocs VALUES ('legacy.example', 'domain', 'feed', 1700000000.0)")
        con.commit()
    finally:
        con.close()

    add_iocs(
        db,
        [
            IocRecord(
                ioc="new.example",
                kind="domain",
                source="feed",
                first_seen=1_700_100_000.0,
                first_seen_source="feed",
            )
        ],
    )

    rows = {row.ioc: row for row in list_iocs(db, limit=10)}
    assert rows["legacy.example"].first_seen_source == "unknown"
    assert rows["new.example"].first_seen_source == "feed"


def test_load_feed_config_accepts_wrapper_object(tmp_path: pathlib.Path) -> None:
    config = tmp_path / "feeds.json"
    config.write_text(
        '{"feeds": [{"name": "demo", "type": "raw_url", "url": "https://example.test/iocs.txt"}]}',
        encoding="utf-8",
    )
    feeds = load_feed_config(config)
    assert feeds[0]["name"] == "demo"


def test_load_feed_config_accepts_plain_list(tmp_path: pathlib.Path) -> None:
    config = tmp_path / "feeds.json"
    config.write_text(
        '[{"name": "demo", "type": "stix_url", "url": "https://example.test/feed.json"}]',
        encoding="utf-8",
    )
    feeds = load_feed_config(config)
    assert feeds[0]["type"] == "stix_url"


def test_load_feed_config_rejects_invalid_shape(tmp_path: pathlib.Path) -> None:
    config = tmp_path / "feeds.json"
    config.write_text('{"unexpected": true}', encoding="utf-8")
    with pytest.raises(ValueError):
        load_feed_config(config)


def test_ioc_db_sync_supports_raw_url(monkeypatch, tmp_path: pathlib.Path) -> None:
    from dfs.modules.intelligence import ioc_db

    db = tmp_path / "iocs.db"
    monkeypatch.setattr(
        ioc_db, "http_get", lambda *_a, **_k: b"192.0.2.4\nhttps://example.test/x\n"
    )
    monkeypatch.setattr(
        ioc_db,
        "detect_iocs",
        lambda raw, location: [
            types.SimpleNamespace(ioc="192.0.2.4", kind="ipv4", location=location),
            types.SimpleNamespace(ioc="https://example.test/x", kind="url", location=location),
        ],
    )

    result = sync_ioc_feeds(
        db, [{"name": "raw", "type": "raw_url", "url": "https://example.test/iocs.txt"}], force=True
    )

    assert result["total_added"] == 2
    rows = list_iocs(db, limit=10)
    assert {row.ioc for row in rows} == {"192.0.2.4", "https://example.test/x"}
    # A text body carries no timestamp, so the run's clock is the only one there is.
    assert {row.first_seen_source for row in rows} == {"import"}


def test_ioc_db_sync_supports_taxii(monkeypatch, tmp_path: pathlib.Path) -> None:
    from dfs.modules.intelligence import ioc_db

    db = tmp_path / "iocs.db"
    seen: dict[str, object] = {}

    def _taxii(api_root_url, **kwargs):
        seen["api_root_url"] = api_root_url
        seen.update(kwargs)
        return [types.SimpleNamespace(ioc="192.0.2.5", kind="ipv4", feed_timestamp=None)]

    monkeypatch.setattr(ioc_db, "load_taxii_indicators", _taxii)

    result = sync_ioc_feeds(
        db,
        [
            {
                "name": "taxii",
                "type": "taxii",
                "api_root_url": "https://taxii.example/api",
                "collection_id": "abc",
                "limit": 9,
            }
        ],
        force=True,
    )

    assert result["feeds"][0]["status"] == "updated"
    assert seen["api_root_url"] == "https://taxii.example/api"
    assert seen["collection_id"] == "abc"
    assert seen["limit"] == 9


def test_every_feed_type_forwards_the_exchange_deadline(
    monkeypatch, tmp_path: pathlib.Path
) -> None:
    """A feed on a slow link needs its ceiling raised for every feed type, not just one."""
    from dfs.modules.intelligence import ioc_db

    db = tmp_path / "iocs.db"
    seen: dict[str, float | None] = {}

    def _stix(url, **kwargs):
        seen["stix_url"] = kwargs.get("deadline_s")
        return []

    def _taxii(url, **kwargs):
        seen["taxii"] = kwargs.get("deadline_s")
        return []

    def _get(url, **kwargs):
        seen["raw_url"] = kwargs.get("deadline_s")
        return b""

    def _get_json(url, **kwargs):
        seen["otx"] = kwargs.get("deadline_s")
        return {"results": []}

    monkeypatch.setattr(ioc_db, "load_stix_indicators_from_url", _stix)
    monkeypatch.setattr(ioc_db, "load_taxii_indicators", _taxii)
    monkeypatch.setattr(ioc_db, "http_get", _get)
    monkeypatch.setattr(ioc_db, "http_get_json", _get_json)

    result = sync_ioc_feeds(
        db,
        [
            {"name": "s", "type": "stix_url", "url": "https://example.test/bundle.json"},
            {"name": "t", "type": "taxii", "api_root_url": "https://taxii.example/api"},
            {"name": "o", "type": "otx", "api_key": "key"},
            {"name": "r", "type": "raw_url", "url": "https://example.test/iocs.txt"},
        ],
        force=True,
        deadline_s=45.0,
    )

    assert [feed["status"] for feed in result["feeds"]] == ["updated"] * 4
    assert seen == {"stix_url": 45.0, "taxii": 45.0, "otx": 45.0, "raw_url": 45.0}


def test_ioc_db_sync_supports_otx_via_secret(monkeypatch, tmp_path: pathlib.Path) -> None:
    from dfs.modules.intelligence import ioc_db

    db = tmp_path / "iocs.db"
    monkeypatch.setattr(
        ioc_db, "load_secrets", lambda: types.SimpleNamespace(OTX_API_KEY="secret-key")
    )
    monkeypatch.setattr(
        ioc_db,
        "http_get_json",
        lambda url, headers, **_kwargs: {
            "results": [
                {
                    "indicators": [
                        {"indicator": "evil.example", "type": "domain"},
                        {"indicator": "", "type": "domain"},
                    ]
                },
                {"ignored": True},
            ]
        },
    )

    result = sync_ioc_feeds(db, [{"name": "otx", "type": "otx"}], force=True)

    assert result["total_added"] == 1
    rows = list_iocs(db, limit=10)
    assert rows[0].ioc == "evil.example"
    assert rows[0].kind == "domain"


def test_ioc_db_sync_records_error_state(monkeypatch, tmp_path: pathlib.Path) -> None:
    from dfs.modules.intelligence import ioc_db

    db = tmp_path / "iocs.db"
    monkeypatch.setattr(
        ioc_db,
        "load_stix_indicators_from_url",
        lambda _url, **_kwargs: (_ for _ in ()).throw(RuntimeError("boom")),
    )

    result = sync_ioc_feeds(
        db,
        [{"name": "broken", "type": "stix_url", "url": "https://example.test/feed.json"}],
        force=True,
    )

    assert result["feeds"][0]["status"] == "error"
    con = sqlite3.connect(str(db))
    try:
        row = con.execute(
            "SELECT last_error, last_count FROM ioc_feed_sync WHERE feed_name='broken'"
        ).fetchone()
    finally:
        con.close()
    assert row == ("boom", 0)


def test_ioc_db_sync_rejects_unsupported_feed_type(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "iocs.db"
    result = sync_ioc_feeds(db, [{"name": "bad", "type": "nope"}], force=True)
    assert result["feeds"][0]["status"] == "error"


def test_two_feeds_in_one_sync_do_not_lock_each_other_out(
    monkeypatch, tmp_path: pathlib.Path
) -> None:
    """The second feed used to wait five seconds and be recorded as 'database is locked'."""
    from dfs.modules.intelligence import ioc_db

    db = tmp_path / "iocs.db"

    def _stix(url, **_kwargs):
        value = "evil-a.example" if url.endswith("/a.json") else "evil-b.example"
        return [types.SimpleNamespace(ioc=value, kind="domain", feed_timestamp=None)]

    monkeypatch.setattr(ioc_db, "load_stix_indicators_from_url", _stix)

    result = sync_ioc_feeds(
        db,
        [
            {"name": "feed-a", "type": "stix_url", "url": "https://example.test/a.json"},
            {"name": "feed-b", "type": "stix_url", "url": "https://example.test/b.json"},
        ],
        force=True,
    )

    assert [feed["status"] for feed in result["feeds"]] == ["updated", "updated"]
    assert result["total_added"] == 2
    assert {row.ioc for row in list_iocs(db, limit=10)} == {
        "evil-a.example",
        "evil-b.example",
    }
