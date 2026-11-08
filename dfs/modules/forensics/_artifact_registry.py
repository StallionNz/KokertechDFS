from __future__ import annotations

import dataclasses
import json
import pathlib
from collections.abc import Callable
from typing import Any

from defusedxml.ElementTree import ParseError, fromstring

from dfs.modules.forensics.aleapp_compat import ALEAPP_METADATA_FILENAMES
from dfs.modules.forensics.parsers import (
    decode_protobuf_file,
    parse_accounts_artifacts,
    parse_app_usage_artifacts,
    parse_bluetooth_artifacts,
    parse_notifications_artifacts,
    parse_wifi_history_artifacts,
)

ArtifactLoader = Callable[[pathlib.Path], list[dict[str, Any]]]
_APP_DATA_LIMIT = 40
_FILE_SIZE_LIMIT = 1_000_000


@dataclasses.dataclass(frozen=True)
class ArtifactParserSpec:
    parser_id: str
    artifact_name: str
    artifact_family: str
    filenames: tuple[str, ...]
    loader: ArtifactLoader | None = None


REGISTRY: tuple[ArtifactParserSpec, ...] = (
    ArtifactParserSpec("android-sms", "Android SMS", "sms", ("sms.json",)),
    ArtifactParserSpec("android-contacts", "Android Contacts", "contacts", ("contacts.json",)),
    ArtifactParserSpec(
        "android-call-logs", "Android Call Logs", "call_logs", ("call_logs.json", "calls.json")
    ),
    ArtifactParserSpec(
        "android-browser",
        "Browser Artifacts",
        "browser",
        ("browser.json", "history.json", "bookmarks.json", "downloads.json"),
    ),
    ArtifactParserSpec(
        "android-messaging",
        "Messaging Artifacts",
        "messaging",
        ("messaging.json", "messages.json", "whatsapp.json", "telegram.json", "signal.json"),
    ),
    ArtifactParserSpec("android-media", "Media Artifacts", "media", ("media.json", "photos.json")),
    ArtifactParserSpec("android-location", "Location Artifacts", "location", ("location.json",)),
    ArtifactParserSpec(
        "android-accounts",
        "Android Accounts",
        "accounts",
        ("accounts.json", "accounts.xml", "*accounts*.json", "*accounts*.xml"),
        parse_accounts_artifacts,
    ),
    ArtifactParserSpec(
        "android-app-usage",
        "Android App Usage",
        "app_usage",
        ("app_usage.json", "usagestats.json", "*usagestats*.xml"),
        parse_app_usage_artifacts,
    ),
    ArtifactParserSpec(
        "android-wifi-history",
        "Wi-Fi History",
        "wifi_history",
        ("wifi_history.json", "wifi_history.xml", "*wifi*.json", "*Wifi*.xml"),
        parse_wifi_history_artifacts,
    ),
    ArtifactParserSpec(
        "android-bluetooth",
        "Bluetooth Artifacts",
        "bluetooth",
        (
            "bluetooth.json",
            "bluetooth.xml",
            "*bluetooth*.json",
            "*bluetooth*.xml",
            "bt_config.conf",
        ),
        parse_bluetooth_artifacts,
    ),
    ArtifactParserSpec(
        "android-notifications",
        "Notification Artifacts",
        "notifications",
        ("notifications.json", "notifications.xml", "*notifications*.json", "*notifications*.xml"),
        parse_notifications_artifacts,
    ),
)


def iter_registered_artifacts(
    input_dir: pathlib.Path, *, failed_files: list[dict[str, str]] | None = None
) -> list[dict[str, Any]]:
    """Return one artifact per registry spec, naming every candidate it could not read.

    The spec's filenames are alternatives for the same evidence, so only the first
    candidate that yields records becomes the artifact — emitting a second copy
    would double-count records that a device or an export wrote twice. The scan
    keeps going after that point for one reason: a later candidate that matches
    the same spec and cannot be decoded is evidence the registry tried to read,
    and stopping at the first success left it unreported.
    """
    out: list[dict[str, Any]] = []
    for spec in REGISTRY:
        emitted = False
        for path in _candidate_paths(input_dir, spec.filenames):
            outcome = _records_for_spec(spec, path)
            if outcome.error is not None:
                if failed_files is not None:
                    failed_files.append(
                        {"path": str(path), "parser_id": spec.parser_id, "error": outcome.error}
                    )
                continue
            records = outcome.records
            if emitted or not records:
                continue
            out.append(
                {
                    "artifact_name": spec.artifact_name,
                    "artifact_family": spec.artifact_family,
                    "parser_id": spec.parser_id,
                    "source_file": str(path),
                    "records": records,
                    "summary": {"record_count": len(records), "filename": path.name},
                }
            )
            emitted = True
    return out


def parse_app_data_artifacts(
    input_dir: pathlib.Path, *, scan_info: dict[str, Any] | None = None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Read the unregistered JSON/XML and protobuf files in a dump.

    This sweep used to return nothing at all when the directory looked like an
    ALEAPP export, so one ``.tsv`` (or a LAVA marker) also hid every app-data
    and protobuf file from ``app_data`` and ``protobuf_files``. Only the files
    ALEAPP writes about its own export are skipped now; everything else the
    caps allow is read, and a dump that is an ALEAPP export is still a dump.
    """
    app_data: list[dict[str, Any]] = []
    protobufs: list[dict[str, Any]] = []
    registered_names = {
        name for spec in REGISTRY for name in spec.filenames if "*" not in name and "?" not in name
    }
    for path in sorted(input_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.name in registered_names or path.name in ALEAPP_METADATA_FILENAMES:
            continue
        size = path.stat().st_size
        is_app_data = path.suffix.lower() in {".xml", ".json"}
        is_protobuf = (
            path.suffix.lower() in {".pb", ".pbf", ".protobuf", ".proto", ".bin", ".dat"}
            or "proto" in path.name.lower()
        )
        if size > _FILE_SIZE_LIMIT and (is_app_data or is_protobuf):
            if scan_info is not None:
                scan_info["oversized_files"].append(str(path))
            continue
        if is_app_data:
            parsed = _parse_app_data_file(path)
            if parsed is not None:
                app_data.append(parsed)
            continue
        if _looks_like_protobuf_candidate(path, size=size):
            parsed = _parse_protobuf_file(path)
            if parsed is not None:
                protobufs.append(parsed)
    if scan_info is not None:
        scan_info["app_data_truncated"] = len(app_data) > _APP_DATA_LIMIT
        scan_info["protobuf_truncated"] = len(protobufs) > _APP_DATA_LIMIT
    return app_data[:_APP_DATA_LIMIT], protobufs[:_APP_DATA_LIMIT]


def _load_json(path: pathlib.Path) -> Any | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None


def _candidate_paths(input_dir: pathlib.Path, patterns: tuple[str, ...]) -> list[pathlib.Path]:
    seen: set[str] = set()
    out: list[pathlib.Path] = []
    for pattern in patterns:
        matches = (
            sorted(input_dir.rglob(pattern))
            if any(token in pattern for token in "*?[]")
            else [input_dir / pattern]
        )
        for path in matches:
            if not path.exists() or not path.is_file():
                continue
            key = str(path)
            if key in seen:
                continue
            seen.add(key)
            out.append(path)
    return out


@dataclasses.dataclass(frozen=True)
class _RecordOutcome:
    records: list[dict[str, Any]]
    status: str
    error: str | None = None


def _records_for_spec(spec: ArtifactParserSpec, path: pathlib.Path) -> _RecordOutcome:
    try:
        if spec.loader is not None:
            records = [item for item in spec.loader(path) if isinstance(item, dict)]
        else:
            records = _records_from_payload(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, UnicodeError, ValueError, TypeError, ParseError) as exc:
        return _RecordOutcome([], "failed", f"{type(exc).__name__}: {exc}")
    return _RecordOutcome(records, "ok" if records else "empty")


def _records_from_payload(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        expanded: list[dict[str, Any]] = []
        for key, value in payload.items():
            if isinstance(value, list):
                for item in value:
                    if isinstance(item, dict):
                        expanded.append({"_section": key, **item})
        if expanded:
            return expanded
        return [payload]
    return []


def _parse_app_data_file(path: pathlib.Path) -> dict[str, Any] | None:
    if path.stat().st_size > _FILE_SIZE_LIMIT:
        return None
    if path.suffix.lower() == ".json":
        data = _load_json(path)
        if not isinstance(data, dict):
            return None
        preview = [
            {"key": str(key), "value": _value_preview(value)}
            for key, value in list(data.items())[:8]
        ]
        return {
            "source_file": str(path),
            "format": "json",
            "key_count": len(data),
            "preview": preview,
        }
    try:
        root = fromstring(path.read_text(encoding="utf-8", errors="ignore"))
    except (OSError, ParseError, TypeError, ValueError):
        return None
    preview = []
    for child in list(root)[:12]:
        key = child.attrib.get("name") or child.tag
        text = (child.text or "").strip()
        if not text:
            attrs = {k: v for k, v in child.attrib.items() if k != "name"}
            text = ", ".join(f"{k}={v}" for k, v in attrs.items())
        preview.append({"key": key, "value": text[:160]})
    return {
        "source_file": str(path),
        "format": "xml",
        "root_tag": root.tag,
        "key_count": len(preview),
        "preview": preview,
    }


def _looks_like_protobuf_candidate(path: pathlib.Path, *, size: int | None = None) -> bool:
    suffix = path.suffix.lower()
    file_size = path.stat().st_size if size is None else size
    if suffix in {".pb", ".pbf", ".protobuf", ".proto", ".bin", ".dat"}:
        return file_size <= _FILE_SIZE_LIMIT
    return "proto" in path.name.lower() and file_size <= _FILE_SIZE_LIMIT


def _parse_protobuf_file(path: pathlib.Path) -> dict[str, Any] | None:
    return decode_protobuf_file(path)


def _value_preview(value: Any) -> str:
    if isinstance(value, (str, int, float, bool)) or value is None:
        return str(value)[:120]
    if isinstance(value, list):
        return f"list[{len(value)}]"
    if isinstance(value, dict):
        return f"dict[{len(value)}]"
    return type(value).__name__
