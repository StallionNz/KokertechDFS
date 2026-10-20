"""Tests for case-neutral high-risk auth log persistence."""

from __future__ import annotations

from pathlib import Path

import pytest

from kokertechdfs.auth_log import append_auth_record, read_auth_records

pytestmark = pytest.mark.gui


class TestAuthLog:
    """Authorization records are persisted to a JSONL file."""

    def test_append_creates_file(self, tmp_path: Path) -> None:
        log = tmp_path / "auth-log.jsonl"
        append_auth_record(
            "exploit.adb_tcp.connect",
            device_serial="emulator-5554",
            result={"ok": True, "message": "Connected"},
            log_path=log,
        )
        assert log.is_file()
        records = read_auth_records(log)
        assert len(records) == 1
        assert records[0]["action_id"] == "exploit.adb_tcp.connect"
        assert records[0]["device_serial"] == "[REDACTED]…5554"
        assert "emulator-5554" not in log.read_text(encoding="utf-8")

    def test_append_multiple_records(self, tmp_path: Path) -> None:
        log = tmp_path / "auth-log.jsonl"
        append_auth_record("action.one", log_path=log)
        append_auth_record("action.two", log_path=log)
        records = read_auth_records(log)
        assert len(records) == 2
        assert records[0]["action_id"] == "action.one"
        assert records[1]["action_id"] == "action.two"

    def test_read_empty_when_no_file(self, tmp_path: Path) -> None:
        log = tmp_path / "nonexistent.jsonl"
        records = read_auth_records(log)
        assert records == []

    def test_record_has_timestamp(self, tmp_path: Path) -> None:
        log = tmp_path / "auth-log.jsonl"
        append_auth_record("test.action", log_path=log)
        records = read_auth_records(log)
        assert "timestamp" in records[0]
        assert "T" in records[0]["timestamp"]  # ISO 8601

    def test_record_has_operator(self, tmp_path: Path) -> None:
        log = tmp_path / "auth-log.jsonl"
        append_auth_record("test.action", log_path=log)
        records = read_auth_records(log)
        assert records[0]["operator"]  # non-empty

    def test_result_summary_captured(self, tmp_path: Path) -> None:
        log = tmp_path / "auth-log.jsonl"
        append_auth_record(
            "test.action",
            result={"ok": False, "error": "Device offline"},
            log_path=log,
        )
        records = read_auth_records(log)
        assert records[0]["result_summary"]["ok"] is False
        assert records[0]["result_summary"]["error"] == "Device offline"

    def test_no_device_serial(self, tmp_path: Path) -> None:
        log = tmp_path / "auth-log.jsonl"
        append_auth_record("test.action", log_path=log)
        records = read_auth_records(log)
        assert records[0]["device_serial"] is None
