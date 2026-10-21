"""The audit trail must show what was written, not what the reader invented.

Two failures lived in the reader of a runtime session's event log: an unparseable
line was substituted with ``event_type: raw`` and a fresh ``_utc_now()`` timestamp,
so a corrupted row sorted to the end of the timeline as if it had just happened,
and the status beside the events was a ``path.exists()`` check that answered ``ok``
for a file it never opened (scan F-7).
"""

from __future__ import annotations

import json
import pathlib
import types

from dfs.core._case_runtime import (
    _runtime_session_detail_payload,
    _runtime_session_events,
    _runtime_session_log_status,
)


def _session(logs_path: str | None = "logs/runtime.jsonl") -> types.SimpleNamespace:
    return types.SimpleNamespace(logs_path=logs_path, event_count=0)


def _case(tmp_path: pathlib.Path, lines: list[str]) -> pathlib.Path:
    case_dir = tmp_path / "case"
    (case_dir / "logs").mkdir(parents=True)
    (case_dir / "logs" / "runtime.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return case_dir


def test_an_unparseable_line_carries_no_invented_timestamp(tmp_path: pathlib.Path) -> None:
    case_dir = _case(
        tmp_path,
        [
            json.dumps({"timestamp_utc": "2026-10-21T00:00:00+00:00", "event_type": "start"}),
            '{"timestamp_utc": "2026-10-21T00:00:01+00:00", "event_ty',
        ],
    )

    events = _runtime_session_events(case_dir, _session())

    assert len(events) == 2
    assert events[0]["event"]["event_type"] == "start"
    record = events[1]["event"]
    assert record["event_type"] == "unparsed"
    assert record["timestamp_utc"] is None
    assert record["line_number"] == 2
    assert record["message"].startswith('{"timestamp_utc"')
    assert record["error"]


def test_a_well_formed_log_is_unchanged(tmp_path: pathlib.Path) -> None:
    payloads = [
        {"timestamp_utc": "2026-10-21T00:00:00+00:00", "event_type": "start"},
        {"timestamp_utc": "2026-10-21T00:00:01+00:00", "event_type": "stop"},
    ]
    case_dir = _case(tmp_path, [json.dumps(payload) for payload in payloads])

    events = _runtime_session_events(case_dir, _session())

    assert [entry["event"] for entry in events] == payloads
    assert [entry["cursor"] for entry in events] == [1, 2]


def test_an_absent_log_is_empty_and_not_an_error(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    case_dir.mkdir()

    assert _runtime_session_log_status(case_dir, _session())["status"] == "empty"


def test_a_path_that_is_not_a_file_is_unreadable_not_ok(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    (case_dir / "logs" / "runtime.jsonl").mkdir(parents=True)

    status = _runtime_session_log_status(case_dir, _session())

    assert status["status"] != "ok"
    assert status["status"] == "unreadable"
    assert "directory" in status["error"]


def test_an_unreadable_permission_is_reported(tmp_path: pathlib.Path, monkeypatch) -> None:
    case_dir = _case(tmp_path, ["{}"])

    def denied(self: pathlib.Path, mode: str = "rb", *args: object, **kwargs: object):
        raise PermissionError("access is denied")

    monkeypatch.setattr(pathlib.Path, "open", denied)

    status = _runtime_session_log_status(case_dir, _session())

    assert status["status"] == "unreadable"
    assert "PermissionError" in status["error"]


def test_a_readable_log_reports_ok(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path, ["{}"])

    assert _runtime_session_log_status(case_dir, _session())["status"] == "ok"


def test_a_log_that_fails_partway_is_unreadable_not_ok(tmp_path: pathlib.Path, monkeypatch) -> None:
    """A one-byte probe answered ``ok`` for a file whose real read then failed."""
    case_dir = _case(tmp_path, ["{}"])

    def failing_read_text(self: pathlib.Path, *args: object, **kwargs: object) -> str:
        raise OSError("the device was disconnected mid-read")

    monkeypatch.setattr(pathlib.Path, "read_text", failing_read_text)

    status = _runtime_session_log_status(case_dir, _session())

    assert status["status"] == "unreadable"
    assert "disconnected mid-read" in status["error"]
    assert _runtime_session_events(case_dir, _session()) == []


def test_a_log_that_is_not_utf8_is_unreadable_and_yields_no_events(
    tmp_path: pathlib.Path,
) -> None:
    case_dir = tmp_path / "case"
    (case_dir / "logs").mkdir(parents=True)
    (case_dir / "logs" / "runtime.jsonl").write_bytes(b'\xff\xfe{"event_type": "start"}\n')

    status = _runtime_session_log_status(case_dir, _session())

    assert status["status"] == "unreadable"
    assert "UnicodeDecodeError" in status["error"]
    # It used to escape the reader as a raised exception: a corrupt log crashed
    # the details view while the status beside it said ``ok``.
    assert _runtime_session_events(case_dir, _session()) == []


def _detail_session(**overrides: object) -> types.SimpleNamespace:
    fields: dict[str, object] = {
        "session_id": "rt-1",
        "name": "hook",
        "app_id": "app",
        "session_kind": "hook",
        "attach_mode": "spawn",
        "status": "active",
        "device_id": None,
        "pid": None,
        "connect_count": 0,
        "reload_count": 0,
        "event_count": 1,
        "last_event_at_utc": None,
        "active_script_id": None,
        "script_inventory": [],
        "logs_path": "logs/runtime.jsonl",
        "summary_path": None,
        "latest_message": None,
        "error_message": None,
        "recovery_hint": None,
        "metadata": {},
        "result_artifact_ids": [],
        "updated_at_utc": None,
        "started_at_utc": None,
        "last_connected_at_utc": None,
        "ended_at_utc": None,
    }
    fields.update(overrides)
    return types.SimpleNamespace(**fields)


def test_the_details_view_reads_the_log_once(tmp_path: pathlib.Path, monkeypatch) -> None:
    """The verdict, the stream and the tail describe one read of one file."""
    case_dir = _case(tmp_path, [json.dumps({"event_type": "start"})])
    reads: list[str] = []
    original = pathlib.Path.read_text

    def counting(self: pathlib.Path, *args: object, **kwargs: object) -> str:
        if self.name == "runtime.jsonl":
            reads.append(self.name)
        return original(self, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(pathlib.Path, "read_text", counting)

    detail = _runtime_session_detail_payload(case_dir, _detail_session())

    assert len(reads) == 1
    assert detail["logs_status"] == "ok"
    assert detail["event_stream"]["returned_count"] == 1
    assert detail["events_tail"]
