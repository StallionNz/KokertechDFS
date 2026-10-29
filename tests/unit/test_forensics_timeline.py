import json
import pathlib

from dfs.modules.forensics.timeline import build_timeline, build_timeline_report


def test_build_timeline_sorts() -> None:
    events = build_timeline(
        sms=[{"date_ms": 20, "body": "b"}],
        call_logs=[{"date_ms": 10, "number": "+1"}],
        notifications=[{"posted_at_ms": 15, "title": "Alert"}],
    )
    assert events[0].ts_ms == 10
    assert [item.ts_ms for item in events] == [10, 15, 20]


def test_build_timeline_report_normalizes_browser_and_media(tmp_path: pathlib.Path) -> None:
    browser = tmp_path / "browser.json"
    media = tmp_path / "media.json"
    browser.write_text(
        json.dumps(
            {"history": [{"url": "https://example.com", "last_visit_time_raw": 13217451500000000}]}
        ),
        encoding="utf-8",
    )
    media.write_text(
        json.dumps([{"path": "/sdcard/DCIM/IMG_20240203_040506.jpg", "kind": "image"}]),
        encoding="utf-8",
    )

    report = build_timeline_report(browser_path=browser, media_path=media)

    assert report["event_count"] == 2
    assert report["summary"]["source_counts"]["browser"] == 1
    assert report["summary"]["source_counts"]["media"] == 1


def _sms_with_six_messages(tmp_path: pathlib.Path) -> pathlib.Path:
    sms = [
        {"address": "+1", "body": f"m{index}", "date_ms": 1_700_000_000_000 + index * 60_000}
        for index in range(6)
    ]
    path = tmp_path / "sms.json"
    path.write_text(json.dumps(sms), encoding="utf-8")
    return path


def test_a_capped_timeline_keeps_the_newest_and_counts_what_it_dropped(
    tmp_path: pathlib.Path,
) -> None:
    """A capped timeline used to return the oldest events and claim they were all.

    With ``max_events=3`` over six messages it kept m0..m2 — the earliest activity,
    dropping the most recent three — and the payload carried no sign that anything
    was missing, so 5,000 events read as a complete timeline.
    """
    sms = _sms_with_six_messages(tmp_path)

    report = build_timeline_report(sms_path=sms, max_events=3)

    assert [event["summary"] for event in report["events"]] == ["m3", "m4", "m5"]
    assert report["event_count"] == 3
    assert report["truncated"] is True
    assert report["hidden_count"] == 3
    assert report["summary"]["first_ts_ms"] == 1_700_000_000_000 + 3 * 60_000


def test_a_timeline_within_the_cap_is_not_marked_truncated(tmp_path: pathlib.Path) -> None:
    """The marker must mean something: a complete timeline reports no omission."""
    sms = _sms_with_six_messages(tmp_path)

    report = build_timeline_report(sms_path=sms, max_events=6)

    assert report["event_count"] == 6
    assert report["truncated"] is False
    assert report["hidden_count"] == 0


def test_build_timeline_report_handles_phase_one_forensics_sources(tmp_path: pathlib.Path) -> None:
    accounts = tmp_path / "accounts.json"
    app_usage = tmp_path / "usagestats.json"
    wifi = tmp_path / "wifi_history.json"
    bluetooth = tmp_path / "bluetooth.json"
    notifications = tmp_path / "notifications.json"
    accounts.write_text(
        json.dumps([{"name": "alice@example.com", "last_authenticated_ms": 1710000000000}]),
        encoding="utf-8",
    )
    app_usage.write_text(
        json.dumps({"events": [{"package": "com.example", "timestamp_ms": 1710000005000}]}),
        encoding="utf-8",
    )
    wifi.write_text(
        json.dumps([{"ssid": "CorpWifi", "last_connected_ms": 1710000010000}]), encoding="utf-8"
    )
    bluetooth.write_text(
        json.dumps([{"name": "Watch", "last_seen_ms": 1710000015000}]), encoding="utf-8"
    )
    notifications.write_text(
        json.dumps([{"title": "Alert", "posted_at_ms": 1710000020000}]), encoding="utf-8"
    )

    report = build_timeline_report(
        accounts_path=accounts,
        app_usage_path=app_usage,
        wifi_history_path=wifi,
        bluetooth_path=bluetooth,
        notifications_path=notifications,
    )

    assert report["event_count"] == 5
    assert report["summary"]["source_counts"]["accounts"] == 1
    assert report["summary"]["source_counts"]["notifications"] == 1
