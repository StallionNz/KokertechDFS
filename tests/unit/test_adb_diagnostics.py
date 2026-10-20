"""Tests for kokertechdfs.adb_diagnostics checks."""

from __future__ import annotations

from typing import Any

import pytest


class _FakeProc:
    returncode = 0
    stdout = ""
    stderr = ""


@pytest.fixture()
def _fake_adb(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("kokertechdfs.adb_diagnostics.shutil.which", lambda _name: "/fake/adb")


def _patch_adb_output(monkeypatch: pytest.MonkeyPatch, stdout: str) -> None:
    proc = _FakeProc()
    proc.stdout = stdout

    def _run(*_args: Any, **_kwargs: Any) -> _FakeProc:
        return proc

    monkeypatch.setattr("kokertechdfs.adb_diagnostics.subprocess.run", _run)


def test_device_detection_with_connected_device(
    monkeypatch: pytest.MonkeyPatch, _fake_adb: None
) -> None:
    """A connected device must produce a count-based message.

    Regression: the message used ``len / devices`` (dividing the builtin),
    which raised TypeError the moment a device was actually attached —
    so the one status users most need to read was the one that never
    rendered.
    """
    from kokertechdfs.adb_diagnostics import _check_devices

    _patch_adb_output(monkeypatch, "List of devices attached\nABC123\tdevice\n")
    result = _check_devices()
    assert result.ok
    assert result.message == "1 device(s) connected: ABC123"


def test_device_detection_multiple_devices(
    monkeypatch: pytest.MonkeyPatch, _fake_adb: None
) -> None:
    from kokertechdfs.adb_diagnostics import _check_devices

    _patch_adb_output(monkeypatch, "List of devices attached\nABC123\tdevice\nDEF456\tdevice\n")
    result = _check_devices()
    assert result.ok
    assert result.message.startswith("2 device(s) connected: ABC123, DEF456")


def test_device_detection_unauthorized(monkeypatch: pytest.MonkeyPatch, _fake_adb: None) -> None:
    from kokertechdfs.adb_diagnostics import _check_devices

    _patch_adb_output(monkeypatch, "List of devices attached\nABC123\tunauthorized\n")
    result = _check_devices()
    assert not result.ok
    assert "unauthorized" in result.message
    assert "Allow USB debugging" in result.hint


def test_device_detection_none(monkeypatch: pytest.MonkeyPatch, _fake_adb: None) -> None:
    from kokertechdfs.adb_diagnostics import _check_devices

    _patch_adb_output(monkeypatch, "List of devices attached\n")
    result = _check_devices()
    assert not result.ok
    assert result.message == "No devices detected"
