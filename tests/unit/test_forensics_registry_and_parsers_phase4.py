import json
import pathlib

from dfs.modules.forensics import _artifact_registry as registry_mod
from dfs.modules.forensics._artifact_registry import (
    iter_registered_artifacts,
    parse_app_data_artifacts,
)
from dfs.modules.forensics.parsers import (
    parse_accounts_artifacts,
    parse_app_usage_artifacts,
    parse_bluetooth_artifacts,
    parse_notifications_artifacts,
    parse_wifi_history_artifacts,
)


def test_parse_report_names_a_broken_registered_file(tmp_path: pathlib.Path) -> None:
    from dfs.modules.forensics.artifacts import parse_forensics_directory

    (tmp_path / "sms.json").write_text('[{"body":', encoding="utf-8")
    (tmp_path / "contacts.json").write_text('[{"name": "Alice"}]', encoding="utf-8")

    report = parse_forensics_directory(tmp_path)

    assert report.summary["artifact_count"] == 1
    assert [pathlib.Path(item["path"]).name for item in report.summary["failed_files"]] == [
        "sms.json"
    ]
    assert report.summary["failed_files"][0]["error"]


def test_a_broken_sibling_file_is_reported_after_a_readable_one(tmp_path: pathlib.Path) -> None:
    """The registry used to stop at the first readable candidate in a family.

    ``iter_registered_artifacts`` broke out of the candidate loop once one file
    produced records, so a second file matching the same spec was never read. A
    truncated ``broken_accounts.json`` beside a valid ``accounts.json`` therefore
    left the report claiming a complete scan of one clean accounts artifact.
    """
    from dfs.modules.forensics.artifacts import parse_forensics_directory

    (tmp_path / "accounts.json").write_text(
        json.dumps({"accounts": [{"name": "alice"}]}), encoding="utf-8"
    )
    (tmp_path / "broken_accounts.json").write_text('[{"name":', encoding="utf-8")

    report = parse_forensics_directory(tmp_path)

    assert report.summary["artifact_count"] == 1
    assert [pathlib.Path(item["path"]).name for item in report.summary["failed_files"]] == [
        "broken_accounts.json"
    ]


def test_parse_report_discloses_dropped_app_data_and_oversize_files(tmp_path: pathlib.Path) -> None:
    from dfs.modules.forensics.artifacts import parse_forensics_directory

    for index in range(41):
        (tmp_path / f"settings{index:02}.json").write_text('{"value": 1}', encoding="utf-8")
    (tmp_path / "large.pb").write_bytes(b"x" * 1_000_001)

    summary = parse_forensics_directory(tmp_path).summary

    assert summary["app_data_count"] == 40
    assert summary["truncated_scan"] is True
    assert summary["scan_caps"]["app_data"] == 40
    assert summary["scan_caps"]["file_bytes"] == 1_000_000
    assert str(tmp_path / "large.pb") in summary["oversized_files"]


def test_parse_report_does_not_call_an_exact_cap_truncated(tmp_path: pathlib.Path) -> None:
    from dfs.modules.forensics.artifacts import parse_forensics_directory

    for index in range(40):
        (tmp_path / f"settings{index:02}.json").write_text('{"value": 1}', encoding="utf-8")
    summary = parse_forensics_directory(tmp_path).summary
    assert summary["app_data_count"] == 40
    assert summary["truncated_scan"] is False


def test_forensics_parsers_cover_json_xml_and_text_inputs(tmp_path: pathlib.Path) -> None:
    accounts = tmp_path / "accounts.xml"
    accounts.write_text("<root><account type='google'>alice</account></root>", encoding="utf-8")
    usage = tmp_path / "usagestats.xml"
    usage.write_text(
        "<root><package package='pkg'/><event class='MainActivity'/></root>", encoding="utf-8"
    )
    wifi = tmp_path / "wifi_history.xml"
    wifi.write_text(
        "<root><Network SSID='Cafe'><string name='LastConnectedTime'>123</string></Network></root>",
        encoding="utf-8",
    )
    bt = tmp_path / "bt_config.conf"
    bt.write_text("address=AA:BB,name=Headset\n", encoding="utf-8")
    notifications = tmp_path / "notifications.xml"
    notifications.write_text("<root><notification title='Alert'/></root>", encoding="utf-8")
    usage_json = tmp_path / "usage.json"
    usage_json.write_text(
        json.dumps({"packages": [{"package": "pkg-json"}], "events": [{"class": "JsonActivity"}]}),
        encoding="utf-8",
    )
    usage_list = tmp_path / "usage-list.json"
    usage_list.write_text(json.dumps([{"package": "pkg-list"}]), encoding="utf-8")
    wifi_json = tmp_path / "wifi.json"
    wifi_json.write_text(json.dumps({"networks": [{"ssid": "CafeJson"}]}), encoding="utf-8")
    wifi_list = tmp_path / "wifi-list.json"
    wifi_list.write_text(json.dumps([{"ssid": "CafeList"}]), encoding="utf-8")
    wifi_txt = tmp_path / "wifi.txt"
    wifi_txt.write_text("ssid=CafeTxt,last_connected=123\nignored\n", encoding="utf-8")

    assert parse_accounts_artifacts(accounts)[0]["name"] == "alice"
    assert parse_app_usage_artifacts(usage)[0]["_section"] == "packages"
    assert parse_app_usage_artifacts(usage_json)[1]["_section"] == "events"
    assert parse_app_usage_artifacts(usage_list)[0]["package"] == "pkg-list"
    assert parse_wifi_history_artifacts(wifi)[0]["LastConnectedTime"] == "123"
    assert parse_wifi_history_artifacts(wifi_json)[0]["ssid"] == "CafeJson"
    assert parse_wifi_history_artifacts(wifi_list)[0]["ssid"] == "CafeList"
    assert parse_wifi_history_artifacts(wifi_txt)[0]["ssid"] == "CafeTxt"
    assert parse_bluetooth_artifacts(bt)[0]["name"] == "Headset"
    assert parse_notifications_artifacts(notifications)[0]["title"] == "Alert"


def test_registry_iterates_registered_artifacts_and_app_data(
    tmp_path: pathlib.Path, monkeypatch
) -> None:
    (tmp_path / "accounts.json").write_text(
        json.dumps({"accounts": [{"name": "alice"}]}), encoding="utf-8"
    )
    (tmp_path / "settings.json").write_text(
        json.dumps({"theme": "dark", "count": 2}), encoding="utf-8"
    )
    (tmp_path / "prefs.xml").write_text(
        "<map><string name='theme'>dark</string></map>", encoding="utf-8"
    )
    (tmp_path / "blob.pb").write_bytes(b"\x08\x01")
    (tmp_path / "broken.xml").write_text("<map>", encoding="utf-8")

    monkeypatch.setattr(
        registry_mod,
        "decode_protobuf_file",
        lambda path: {"source_file": str(path), "message_count": 1},
    )

    registered = iter_registered_artifacts(tmp_path)
    app_data, protobufs = parse_app_data_artifacts(tmp_path)
    xml_preview = registry_mod._parse_app_data_file(tmp_path / "prefs.xml")
    json_preview = registry_mod._parse_app_data_file(tmp_path / "settings.json")
    assert (
        registry_mod._records_from_payload({"items": [{"name": "alice"}]})[0]["_section"] == "items"
    )
    assert registry_mod._records_from_payload([{"name": "bob"}])[0]["name"] == "bob"
    assert registry_mod._value_preview([1, 2]) == "list[2]"
    assert registry_mod._value_preview({"a": 1}) == "dict[1]"

    assert registered[0]["artifact_family"] == "accounts"
    assert any(item["format"] == "json" for item in app_data)
    assert any(item["format"] == "xml" for item in app_data)
    assert json_preview and json_preview["format"] == "json"
    assert xml_preview and xml_preview["format"] == "xml"
    assert protobufs[0]["message_count"] == 1
