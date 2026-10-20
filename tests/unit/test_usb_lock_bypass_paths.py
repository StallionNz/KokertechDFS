"""Deterministic coverage for USB lock-bypass operations."""

import subprocess
from unittest.mock import MagicMock, patch

from dfs.modules.exploitation.results import AccessLevel
from dfs.modules.exploitation.usb.lock_bypass import LockBypass

SERIAL = "device-123"


def test_ui_automation_root_and_shell_paths() -> None:
    bypass = LockBypass("adb-custom")
    with patch(
        "dfs.modules.exploitation.usb.lock_bypass.subprocess.run",
        return_value=MagicMock(stdout="uid=0(root)"),
    ):
        result = bypass.bypass(SERIAL, method="ui-automation")
    assert result.success is True
    assert result.access_level is AccessLevel.ROOT

    responses = [
        MagicMock(stdout="uid=2000(shell)"),
        MagicMock(stdout=""),
        MagicMock(stdout=""),
        MagicMock(stdout="14"),
    ]
    with patch(
        "dfs.modules.exploitation.usb.lock_bypass.subprocess.run", side_effect=responses
    ) as run:
        result = bypass.bypass(SERIAL, method="ui-automation")
    assert result.success is True
    assert result.metadata["android_version"] == "14"
    assert run.call_count == 4


def test_ui_automation_failures() -> None:
    bypass = LockBypass()
    with patch(
        "dfs.modules.exploitation.usb.lock_bypass.subprocess.run",
        side_effect=subprocess.TimeoutExpired("adb", 1),
    ):
        result = bypass.bypass(SERIAL, method="ui-automation")
    assert result.error == "Connection timeout"

    with patch(
        "dfs.modules.exploitation.usb.lock_bypass.subprocess.run",
        side_effect=FileNotFoundError(),
    ):
        result = bypass.bypass(SERIAL, method="ui-automation")
    assert "adb not found" in result.error

    with patch(
        "dfs.modules.exploitation.usb.lock_bypass.subprocess.run",
        side_effect=RuntimeError("adb failed"),
    ):
        result = bypass.bypass(SERIAL, method="ui-automation")
    assert result.error == "adb failed"


def test_screenshot_and_backup_commands() -> None:
    bypass = LockBypass("adb")
    with patch(
        "dfs.modules.exploitation.usb.lock_bypass.subprocess.run",
        return_value=MagicMock(),
    ) as run:
        screenshot = bypass.bypass(SERIAL, method="screenshot")
        backup = bypass.bypass(SERIAL, method="backup")
    assert screenshot.success is True
    assert screenshot.metadata["screenshot"] == f"{SERIAL}_lockscreen.png"
    assert backup.success is True
    assert backup.metadata["backup_file"] == f"{SERIAL}_backup.ab"
    assert run.call_count == 3


def test_screenshot_backup_and_dispatch_failures() -> None:
    bypass = LockBypass()
    with patch(
        "dfs.modules.exploitation.usb.lock_bypass.subprocess.run",
        side_effect=OSError("command failed"),
    ):
        assert bypass.bypass(SERIAL, method="screenshot").error == "command failed"
        assert bypass.bypass(SERIAL, method="backup").error == "command failed"

    failed = bypass.bypass(SERIAL, method="unsupported")
    assert failed.success is False
    assert "Unknown method" in failed.error


def test_dry_run_and_result_conversion() -> None:
    bypass = LockBypass()
    result = bypass.bypass(SERIAL, method="backup", dry_run=True)
    assert result.success is True
    converted = bypass.to_exploit_result(result)
    assert converted.success is True
    assert converted.shell_access is True
    assert converted.metadata["method"] == "backup"
