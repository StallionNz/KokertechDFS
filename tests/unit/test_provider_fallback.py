"""Regression tests for the unrooted content-provider extraction fallback.

The SMS / call-log / contacts extractors are root-first (they pull raw
SQLite databases). On unrooted devices they now fall back to
``adb shell content query``, which is what these tests pin down.
"""

from __future__ import annotations

from typing import Any

import pytest

from dfs.core.exceptions import DeviceError
from dfs.modules.extraction import _provider_query as pq
from dfs.modules.extraction.call_logs import CallLogEntry, extract_call_logs
from dfs.modules.extraction.contacts import Contact, extract_contacts
from dfs.modules.extraction.sms import SmsMessage, extract_sms


class _FakeDevices:
    """DeviceManager stand-in returning canned shell output per command."""

    def __init__(
        self, output_by_uri: dict[str, str], *, root: bool = False, fail: bool = False
    ) -> None:
        self._outputs = output_by_uri
        self._root = root
        self._fail = fail
        self.commands: list[str] = []

    def has_root(self, serial: str) -> bool:
        return self._root

    def shell(self, serial: str, command: str, timeout_s: float = 30.0, **_kw: Any) -> str:
        self.commands.append(command)
        if self._fail:
            raise RuntimeError("content: permission denied")
        for uri, out in self._outputs.items():
            if uri in command:
                return out
        return ""


def test_parse_row_payload_joins_values_containing_commas() -> None:
    """Real column values may contain ', ' — those fragments reattach."""
    row = pq._parse_row_payload(
        "0 display_name=Spittle, DE Chris, data1=+64211111111, contact_id=42, body=Hi, there"
    )

    assert row is not None
    assert row["display_name"] == "Spittle, DE Chris"
    assert row["data1"] == "+64211111111"
    assert row["contact_id"] == "42"


def test_provider_query_falls_back_to_bare_query_on_empty_projection() -> None:
    """OEM content tools may reject --projection; a bare query rescues it."""
    devices = _FakeDevices({"content://sms": "Row: 0 address=123, body=hello\n"})
    # Projection attempts hit the same URI and return the same canned rows,
    # so simulate rejection by keying the projected form to empty output.
    devices._outputs = {"content://sms --projection": ""}
    devices.shell = _projection_rejecting_shell(devices)  # type: ignore[assignment]

    rows = pq.provider_query(devices, "SER", "content://sms", ["address", "body"], 10)

    assert rows == [{"address": "123", "body": "hello"}]
    assert any("--projection" in cmd for cmd in devices.commands)


def _projection_rejecting_shell(devices: _FakeDevices):
    def shell(serial: str, command: str, timeout_s: float = 30.0, **_kw: Any) -> str:
        devices.commands.append(command)
        if "--projection" in command:
            return ""
        return "Row: 0 address=123, body=hello\n"

    return shell


def test_extract_sms_uses_provider_when_unrooted() -> None:
    devices = _FakeDevices(
        {
            "content://sms": (
                "Row: 0 address=3232, body=Use verification code 974167, date=1789066513751, type=1\n"
            )
        }
    )

    rows = extract_sms(devices, "SER", limit=10)  # type: ignore[arg-type]

    assert rows == [
        SmsMessage(
            address="3232",
            body="Use verification code 974167",
            date_ms=1789066513751,
            msg_type=1,
        )
    ]


def test_extract_call_logs_uses_provider_when_unrooted() -> None:
    devices = _FakeDevices(
        {
            "content://call_log/calls": (
                "Row: 0 number=+64211111111, date=1789000000000, duration=12, type=1, name=Alice\n"
            )
        }
    )

    rows = extract_call_logs(devices, "SER", limit=10)  # type: ignore[arg-type]

    assert rows == [
        CallLogEntry(
            number="+64211111111",
            date_ms=1789000000000,
            duration_s=12,
            call_type=1,
            cached_name="Alice",
        )
    ]


def test_extract_contacts_joins_names_via_raw_contacts() -> None:
    devices = _FakeDevices(
        {
            "content://com.android.contacts/data/phones": (
                "Row: 0 raw_contact_id=5, data1=+64222222222\n"
            ),
            "content://com.android.contacts/raw_contacts": "Row: 0 _id=5, contact_id=42\n",
            "content://com.android.contacts/contacts": "Row: 0 _id=42, display_name=Alice\n",
        }
    )

    rows = extract_contacts(devices, "SER", limit=10)  # type: ignore[arg-type]

    assert rows == [Contact(display_name="Alice", number="+64222222222", contact_id=42)]


def test_provider_query_result_separates_an_empty_answer_from_a_failed_query() -> None:
    """An empty inbox and an unreadable provider are different facts."""
    empty = pq.provider_query_result(_FakeDevices({}), "SER", "content://sms", ["address"], 10)
    failed = pq.provider_query_result(
        _FakeDevices({}, fail=True), "SER", "content://sms", ["address"], 10
    )

    assert empty.failed is False
    assert empty.rows == []
    assert failed.failed is True
    assert "permission denied" in (failed.error or "")


def test_extract_sms_returns_empty_when_the_provider_answered_with_no_rows() -> None:
    """An unrooted device with an empty inbox is not a missing root."""
    rows = extract_sms(_FakeDevices({}), "SER", limit=10)  # type: ignore[arg-type]

    assert rows == []


def test_extract_call_logs_returns_empty_when_the_provider_answered_with_no_rows() -> None:
    rows = extract_call_logs(_FakeDevices({}), "SER", limit=10)  # type: ignore[arg-type]

    assert rows == []


def test_extract_contacts_returns_empty_when_the_provider_answered_with_no_rows() -> None:
    rows = extract_contacts(_FakeDevices({}), "SER", limit=10)  # type: ignore[arg-type]

    assert rows == []


def test_extract_sms_reports_a_failed_provider_query() -> None:
    """A refused query must not be reported as an empty inbox."""
    with pytest.raises(DeviceError, match="content provider"):
        extract_sms(_FakeDevices({}, fail=True), "SER", limit=10)  # type: ignore[arg-type]
