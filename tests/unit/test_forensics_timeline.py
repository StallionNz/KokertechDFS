import json
import pathlib

import pytest

from dfs.modules.forensics.timeline import build_timeline, build_timeline_report


def test_timeline_reports_bad_manifest_and_source_without_losing_valid_events(
    tmp_path: pathlib.Path,
) -> None:
    case = tmp_path / "case"
    case.mkdir()
    (case / "case_manifest.json").write_text('{"artifacts":', encoding="utf-8")
    bad = tmp_path / "sms.json"
    bad.write_text('[{"body":', encoding="utf-8")
    good = tmp_path / "calls.json"
    good.write_text('[{"date_ms": 1700000000000, "number": "+1"}]', encoding="utf-8")

    report = build_timeline_report(case_dir=case, sms_path=bad, call_logs_path=good)

    assert report["manifest_error"]
    assert report["event_count"] == 1
    rows = {row["family"]: row for row in report["sources"]}
    assert rows["sms"]["status"] == "failed"
    assert rows["sms"]["error"]
    assert rows["call_logs"]["status"] == "ok"
    assert rows["call_logs"]["error"] is None


def test_timeline_names_missing_registered_artifact(tmp_path: pathlib.Path) -> None:
    from dfs.core.case import create_case_workspace, register_case_artifact

    case = tmp_path / "case"
    create_case_workspace(case_dir=case, case_id="CASE", examiner="Examiner", title="Case")
    sms = case / "evidence" / "sms.json"
    sms.write_text("[]", encoding="utf-8")
    register_case_artifact(case_dir=case, path=sms, category="extract-sms", source_command="test")
    sms.unlink()

    report = build_timeline_report(case_dir=case)

    assert len(report["sources"]) == 1
    assert report["sources"][0]["status"] == "failed"
    assert "FileNotFoundError" in report["sources"][0]["error"]


def _parse_report_payload(
    *, artifacts: list[dict[str, object]], failed_files: list[dict[str, str]]
) -> dict[str, object]:
    return {
        "input_dir": "evidence",
        "artifacts": artifacts,
        "summary": {
            "artifact_count": len(artifacts),
            "failed_files": failed_files,
            "truncated_scan": False,
        },
    }


def test_a_parse_report_with_failed_files_is_not_an_empty_timeline_source(
    tmp_path: pathlib.Path,
) -> None:
    """A saved parse report's own failures used to be dropped by the timeline.

    ``build_timeline_report`` read only ``artifacts`` from
    ``parsed_artifacts.json``, so a report whose ``summary.failed_files`` named
    unreadable evidence became a source row with ``status: "empty"`` beside
    ``event_count: 0`` — the same reading as a probe that found nothing.
    """
    parsed = tmp_path / "parsed_artifacts.json"
    parsed.write_text(
        json.dumps(
            _parse_report_payload(
                artifacts=[],
                failed_files=[
                    {"path": "evidence/sms.json", "parser_id": "android-sms", "error": "E: x"}
                ],
            )
        ),
        encoding="utf-8",
    )

    report = build_timeline_report(parsed_artifacts_path=parsed)

    assert report["event_count"] == 0
    row = report["sources"][0]
    assert row["status"] == "failed"
    assert "sms.json" in row["error"]


def test_a_capped_parse_report_is_named_in_the_timeline(tmp_path: pathlib.Path) -> None:
    """A cap reached during the parse belongs to the timeline source too."""
    parsed = tmp_path / "parsed_artifacts.json"
    payload = _parse_report_payload(artifacts=[], failed_files=[])
    payload["summary"].update(  # type: ignore[union-attr]
        {"truncated_scan": True, "scan_caps": {"app_data": 40, "file_bytes": 1_000_000}}
    )
    parsed.write_text(json.dumps(payload), encoding="utf-8")

    report = build_timeline_report(parsed_artifacts_path=parsed)

    row = report["sources"][0]
    assert row["status"] == "failed"
    assert "scan capped" in row["error"]
    # The reason is read by an examiner, so the caps are written as pairs, not
    # as the Python dict repr the summary happens to hold them in.
    assert "app_data=40" in row["error"]
    assert "{" not in row["error"]


def test_a_complete_parse_report_keeps_its_events_and_ok_status(tmp_path: pathlib.Path) -> None:
    """The marker has to mean something: a clean report is neither failed nor empty."""
    parsed = tmp_path / "parsed_artifacts.json"
    parsed.write_text(
        json.dumps(
            _parse_report_payload(
                artifacts=[
                    {
                        "artifact_family": "sms",
                        "records": [{"date_ms": 1_700_000_000_000, "body": "kept"}],
                    }
                ],
                failed_files=[],
            )
        ),
        encoding="utf-8",
    )

    report = build_timeline_report(parsed_artifacts_path=parsed)

    assert report["event_count"] == 1
    assert report["sources"][0]["status"] == "ok"
    assert report["sources"][0]["error"] is None


def test_a_case_timeline_reports_an_incomplete_parse_artifact(tmp_path: pathlib.Path) -> None:
    """The case-registered ``forensics-parse`` artifact carries the shortfall."""
    from dfs.core.case import create_case_workspace, register_case_artifact

    case = tmp_path / "case"
    create_case_workspace(case_dir=case, case_id="CASE", examiner="Examiner", title="Case")
    parsed = case / "derived" / "parsed_artifacts.json"
    parsed.parent.mkdir(parents=True, exist_ok=True)
    parsed.write_text(
        json.dumps(
            _parse_report_payload(
                artifacts=[
                    {
                        "artifact_family": "sms",
                        "records": [{"date_ms": 1_700_000_000_000, "body": "kept"}],
                    }
                ],
                failed_files=[
                    {
                        "path": "evidence/call_logs.json",
                        "parser_id": "android-call-logs",
                        "error": "JSONDecodeError: Expecting value",
                    }
                ],
            )
        ),
        encoding="utf-8",
    )
    register_case_artifact(
        case_dir=case, path=parsed, category="forensics-parse", source_command="test"
    )

    report = build_timeline_report(case_dir=case)

    assert report["event_count"] == 1
    row = report["sources"][0]
    assert row["status"] == "failed"
    assert "call_logs.json" in row["error"]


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


def _undated_sources(tmp_path: pathlib.Path, families: int) -> dict[str, pathlib.Path]:
    """Timestamp-less records: 20 per family is the per-family undated sample cap."""
    payloads = {
        "sms": [{"address": "+1", "body": f"u{index}"} for index in range(20)],
        "call_logs": [{"number": "+2", "type": "missed"} for _ in range(20)],
        "accounts": [{"name": f"user{index}@example.com"} for index in range(20)],
    }
    files = {
        "sms": tmp_path / "sms.json",
        "call_logs": tmp_path / "calls.json",
        "accounts": tmp_path / "accounts.json",
    }
    names = list(payloads)[:families]
    return {name: _write_json(files[name], payloads[name]) for name in names}


def _write_json(path: pathlib.Path, payload: object) -> pathlib.Path:
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_a_sampled_undated_list_says_it_is_a_sample(tmp_path: pathlib.Path) -> None:
    """``undated_items`` is capped at 40 and used to say so only by arithmetic.

    Three families of timestamp-less records give 60 undated items, while the
    payload returned 40 of them beside ``undated_item_count: 60`` and nothing
    said which number described what — so a reader had to subtract to discover
    that the list was a sample.
    """
    sources = _undated_sources(tmp_path, families=3)

    report = build_timeline_report(
        sms_path=sources["sms"],
        call_logs_path=sources["call_logs"],
        accounts_path=sources["accounts"],
    )

    assert report["undated_item_count"] == 60
    assert len(report["undated_items"]) == 40
    assert report["undated_truncated"] is True
    assert report["undated_hidden_count"] == 20
    assert report["undated_max_items"] == 40


def test_a_complete_undated_list_is_not_marked_truncated(tmp_path: pathlib.Path) -> None:
    """The marker has to mean something: 40 of 40 is not a sample."""
    sources = _undated_sources(tmp_path, families=2)

    report = build_timeline_report(sms_path=sources["sms"], call_logs_path=sources["call_logs"])

    assert report["undated_item_count"] == 40
    assert len(report["undated_items"]) == 40
    assert report["undated_truncated"] is False
    assert report["undated_hidden_count"] == 0


def test_an_unwindowed_report_says_no_bound_applied(tmp_path: pathlib.Path) -> None:
    """The window fields exist even when nobody asked for a window."""
    report = build_timeline_report(sms_path=_sms_with_six_messages(tmp_path))

    assert report["since_ms"] is None
    assert report["until_ms"] is None
    assert report["out_of_window_count"] == 0


def test_a_window_returns_only_the_events_inside_it(tmp_path: pathlib.Path) -> None:
    """A window is how a long timeline is paged; it keeps both bounds inclusive."""
    base = 1_700_000_000_000
    report = build_timeline_report(
        sms_path=_sms_with_six_messages(tmp_path),
        since_ms=base + 60_000,
        until_ms=base + 3 * 60_000,
    )

    assert [event["summary"] for event in report["events"]] == ["m1", "m2", "m3"]
    assert report["since_ms"] == base + 60_000
    assert report["until_ms"] == base + 3 * 60_000
    assert report["total_event_count"] == 6
    assert report["out_of_window_count"] == 3
    assert report["truncated"] is False
    assert report["hidden_count"] == 0


def test_a_capped_window_accounts_for_both_kinds_of_omission(tmp_path: pathlib.Path) -> None:
    """``event_count + hidden_count + out_of_window_count`` is still the total."""
    base = 1_700_000_000_000
    report = build_timeline_report(
        sms_path=_sms_with_six_messages(tmp_path),
        since_ms=base + 60_000,
        until_ms=base + 3 * 60_000,
        max_events=2,
    )

    assert [event["summary"] for event in report["events"]] == ["m2", "m3"]
    assert report["hidden_count"] == 1
    assert report["out_of_window_count"] == 3
    assert report["truncated"] is True
    assert (
        report["event_count"] + report["hidden_count"] + report["out_of_window_count"]
        == report["total_event_count"]
    )


def test_a_window_that_ends_before_it_starts_is_refused(tmp_path: pathlib.Path) -> None:
    """An inverted window would silently return nothing and look like no evidence."""
    with pytest.raises(ValueError, match="since_ms"):
        build_timeline_report(
            sms_path=_sms_with_six_messages(tmp_path), since_ms=1_700_000_000_002, until_ms=1
        )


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


def test_an_untimed_wifi_record_is_undated_not_dated_by_its_copy(
    tmp_path: pathlib.Path,
) -> None:
    """The JSON copy's mtime is when it was written here, not when the phone saw it.

    ``build_timeline_report`` dated an untimed media, location, Wi-Fi or
    Bluetooth record from ``fallback_file_ts_ms(path)`` — the mtime of the file
    the timeline reads, which the case wrote during acquisition. The record then
    sorted as the newest observation in the case, and it was counted a second
    time in ``undated_items``.
    """
    wifi = _write_json(tmp_path / "wifi_history.json", [{"ssid": "CorpWifi"}])

    report = build_timeline_report(wifi_history_path=wifi)

    assert report["event_count"] == 0
    assert report["undated_item_count"] == 1
    assert report["sources"][0]["undated_count"] == 1
    assert report["sources"][0]["status"] == "ok"


def test_an_untimed_media_record_is_undated(tmp_path: pathlib.Path) -> None:
    """No field and no file-name time means no observed time, not acquisition time."""
    media = _write_json(tmp_path / "media.json", [{"path": "/sdcard/photo.jpg"}])

    report = build_timeline_report(media_path=media)

    assert report["event_count"] == 0
    assert report["undated_item_count"] == 1


def test_a_media_time_from_the_file_name_says_so(tmp_path: pathlib.Path) -> None:
    """The file name is the evidence's own metadata, so it is kept — and named."""
    media = _write_json(tmp_path / "media.json", [{"path": "/sdcard/DCIM/IMG_20240203_040506.jpg"}])

    report = build_timeline_report(media_path=media)

    event = report["events"][0]
    assert event["ts_source"] == "filename"
    assert event["ts_ms"] == 1706933106000  # 2024-02-03T04:05:06Z


def test_an_observed_timestamp_says_observed(tmp_path: pathlib.Path) -> None:
    """The default has to be the honest one, or every record reads as inferred."""
    sms = _write_json(tmp_path / "sms.json", [{"date_ms": 1_700_000_000_000, "body": "hi"}])

    report = build_timeline_report(sms_path=sms)

    assert report["events"][0]["ts_source"] == "observed"


def test_the_summary_counts_the_inferred_timestamps(tmp_path: pathlib.Path) -> None:
    """A case-level count is what a reader needs; the per-event key is the detail."""
    sms = _write_json(tmp_path / "sms.json", [{"date_ms": 1_700_000_000_000, "body": "hi"}])
    media = _write_json(tmp_path / "media.json", [{"path": "/sdcard/DCIM/IMG_20240203_040506.jpg"}])

    report = build_timeline_report(sms_path=sms, media_path=media)

    assert report["summary"]["ts_source_counts"] == {"observed": 1, "filename": 1}
    assert report["summary"]["inferred_ts_count"] == 1


def test_an_all_observed_timeline_reports_no_inferred_timestamp(
    tmp_path: pathlib.Path,
) -> None:
    sms = _write_json(tmp_path / "sms.json", [{"date_ms": 1_700_000_000_000, "body": "hi"}])

    report = build_timeline_report(sms_path=sms)

    assert report["summary"]["ts_source_counts"] == {"observed": 1}
    assert report["summary"]["inferred_ts_count"] == 0
