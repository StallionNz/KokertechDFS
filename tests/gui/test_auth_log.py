"""Tests for high-risk auth log persistence, chaining and case-local storage."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dfs.core.case import create_case_workspace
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
        outcome = read_auth_records(log)
        assert outcome.status == "ok"
        assert len(outcome.records) == 1
        record = outcome.records[0]
        assert record["action_id"] == "exploit.adb_tcp.connect"
        assert record["device_serial"] == "[REDACTED]…5554"
        assert "emulator-5554" not in log.read_text(encoding="utf-8")

    def test_records_are_chained(self, tmp_path: Path) -> None:
        log = tmp_path / "auth-log.jsonl"
        append_auth_record("action.one", log_path=log)
        append_auth_record("action.two", log_path=log)

        first, second = read_auth_records(log).records
        assert first["prev_hash"] == ""
        assert first["entry_hash"]
        assert second["prev_hash"] == first["entry_hash"]
        assert second["entry_hash"] != first["entry_hash"]

    def test_append_multiple_records(self, tmp_path: Path) -> None:
        log = tmp_path / "auth-log.jsonl"
        append_auth_record("action.one", log_path=log)
        append_auth_record("action.two", log_path=log)
        outcome = read_auth_records(log)
        assert len(outcome.records) == 2
        assert outcome.records[0]["action_id"] == "action.one"
        assert outcome.records[1]["action_id"] == "action.two"

    def test_read_empty_when_no_file(self, tmp_path: Path) -> None:
        log = tmp_path / "nonexistent.jsonl"
        outcome = read_auth_records(log)
        assert outcome.records == []
        assert outcome.status == "empty"

    def test_record_has_timestamp(self, tmp_path: Path) -> None:
        log = tmp_path / "auth-log.jsonl"
        append_auth_record("test.action", log_path=log)
        record = read_auth_records(log).records[0]
        assert "timestamp" in record
        assert "T" in record["timestamp"]  # ISO 8601

    def test_record_has_operator(self, tmp_path: Path) -> None:
        log = tmp_path / "auth-log.jsonl"
        append_auth_record("test.action", log_path=log)
        assert read_auth_records(log).records[0]["operator"]  # non-empty

    def test_result_summary_captured(self, tmp_path: Path) -> None:
        log = tmp_path / "auth-log.jsonl"
        append_auth_record(
            "test.action",
            result={"ok": False, "error": "Device offline"},
            log_path=log,
        )
        summary = read_auth_records(log).records[0]["result_summary"]
        assert summary["ok"] is False
        assert summary["error"] == "Device offline"

    def test_no_device_serial(self, tmp_path: Path) -> None:
        log = tmp_path / "auth-log.jsonl"
        append_auth_record("test.action", log_path=log)
        assert read_auth_records(log).records[0]["device_serial"] is None


class TestAuthLogVerification:
    """A deleted, reordered or edited line is reported, never silently dropped."""

    def test_edited_record_fails_verification(self, tmp_path: Path) -> None:
        log = tmp_path / "auth-log.jsonl"
        for name in ("action.one", "action.two", "action.three"):
            append_auth_record(name, log_path=log)

        lines = log.read_text(encoding="utf-8").splitlines()
        lines[0] = lines[0].replace("action.one", "action.zero")
        log.write_text("\n".join(lines) + "\n", encoding="utf-8")

        outcome = read_auth_records(log)
        assert outcome.status == "failed"
        assert outcome.broken_at == 0
        assert outcome.error

    def test_deleted_record_fails_verification(self, tmp_path: Path) -> None:
        log = tmp_path / "auth-log.jsonl"
        for name in ("action.one", "action.two", "action.three"):
            append_auth_record(name, log_path=log)

        lines = log.read_text(encoding="utf-8").splitlines()
        log.write_text("\n".join([lines[0], lines[2]]) + "\n", encoding="utf-8")

        outcome = read_auth_records(log)
        assert outcome.status == "failed"
        assert outcome.broken_at == 1
        assert len(outcome.records) == 1

    def test_unreadable_line_fails_verification(self, tmp_path: Path) -> None:
        log = tmp_path / "auth-log.jsonl"
        append_auth_record("action.one", log_path=log)
        with open(log, "a", encoding="utf-8") as handle:
            handle.write("{not json\n")

        outcome = read_auth_records(log)
        assert outcome.status == "failed"
        assert outcome.broken_at == 1

    def test_legacy_file_still_reads(self, tmp_path: Path) -> None:
        log = tmp_path / "auth-log.jsonl"
        legacy_records = [
            {"timestamp": "2026-01-01T00:00:00+00:00", "action_id": "old.one"},
            {"timestamp": "2026-01-02T00:00:00+00:00", "action_id": "old.two"},
        ]
        log.write_text(
            "\n".join(json.dumps(record) for record in legacy_records) + "\n",
            encoding="utf-8",
        )

        outcome = read_auth_records(log)
        assert outcome.status == "legacy"
        assert [record["action_id"] for record in outcome.records] == ["old.one", "old.two"]

    def test_appending_to_a_legacy_file_still_works(self, tmp_path: Path) -> None:
        log = tmp_path / "auth-log.jsonl"
        log.write_text(
            json.dumps({"timestamp": "2026-01-01T00:00:00+00:00", "action_id": "old"}) + "\n",
            encoding="utf-8",
        )

        append_auth_record("new.action", log_path=log)
        outcome = read_auth_records(log)
        assert outcome.status == "legacy"
        assert len(outcome.records) == 2

    def test_a_legacy_record_may_not_hide_a_tampered_chain(self, tmp_path: Path) -> None:
        """A mixed file verifies every record that carries a hash.

        The legacy flag is set from the first record that predates the chain, and
        the reader used to skip verification for *every* later record once it was
        set — so one forged pre-chain line made a tampered entry read as
        ``legacy`` with no ``broken_at`` (scan D-3).
        """
        log = tmp_path / "auth-log.jsonl"
        for action in ("action.one", "action.two", "action.three"):
            append_auth_record(action, log_path=log)

        lines = log.read_text(encoding="utf-8").splitlines()
        tampered = json.loads(lines[-1])
        tampered["operator"] = "someone-else"
        lines[-1] = json.dumps(tampered)
        legacy = json.dumps({"timestamp": "2026-01-01T00:00:00+00:00", "action_id": "pre-chain"})
        log.write_text(legacy + "\n" + "\n".join(lines) + "\n", encoding="utf-8")

        outcome = read_auth_records(log)

        assert outcome.status == "failed"
        assert outcome.broken_at == 3
        assert "modified" in (outcome.error or "")


class TestAuthLogCaseStorage:
    """With a case active the audit trail travels with the case."""

    def test_case_dir_writes_inside_the_case(self, tmp_path: Path) -> None:
        case_dir = tmp_path / "case"
        create_case_workspace(case_dir=case_dir, case_id="CASE-AUTH", examiner="Ex", title="Auth")

        path = append_auth_record("exploit.lock.bypass", case_dir=case_dir)

        assert path == case_dir / "logs" / "auth.jsonl"
        assert path.is_file()
        assert path.resolve().is_relative_to(case_dir.resolve())

    def test_case_log_is_readable_by_case(self, tmp_path: Path) -> None:
        case_dir = tmp_path / "case"
        create_case_workspace(case_dir=case_dir, case_id="CASE-AUTH", examiner="Ex", title="Auth")
        append_auth_record("exploit.lock.bypass", case_dir=case_dir)
        append_auth_record("exploit.lock.bypass", case_dir=case_dir)

        outcome = read_auth_records(case_dir=case_dir)

        assert outcome.status == "ok"
        assert len(outcome.records) == 2
