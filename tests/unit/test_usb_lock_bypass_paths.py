"""Deterministic coverage for USB lock-bypass operations."""

import subprocess
from unittest.mock import MagicMock, patch

from dfs.modules.exploitation.results import AccessLevel
from dfs.modules.exploitation.usb.lock_bypass import LockBypass

SERIAL = "device-123"
MODULE = "dfs.modules.exploitation.usb.lock_bypass.subprocess.run"


def test_ui_automation_root_and_shell_paths() -> None:
    bypass = LockBypass("adb-custom")
    with patch(
        MODULE,
        return_value=MagicMock(returncode=0, stdout="uid=0(root)"),
    ):
        result = bypass.bypass(SERIAL, method="ui-automation")
    assert result.success is True
    assert result.access_level is AccessLevel.ROOT

    responses = [
        MagicMock(returncode=0, stdout="uid=2000(shell)"),
        MagicMock(returncode=0, stdout=""),
        MagicMock(returncode=0, stdout=""),
        MagicMock(returncode=0, stdout="14"),
    ]
    with patch(MODULE, side_effect=responses) as run:
        result = bypass.bypass(SERIAL, method="ui-automation")
    assert result.success is True
    assert result.metadata["android_version"] == "14"
    assert run.call_count == 4


def test_ui_automation_failures() -> None:
    bypass = LockBypass()
    with patch(MODULE, side_effect=subprocess.TimeoutExpired("adb", 1)):
        result = bypass.bypass(SERIAL, method="ui-automation")
    assert result.error == "Connection timeout"

    with patch(MODULE, side_effect=FileNotFoundError()):
        result = bypass.bypass(SERIAL, method="ui-automation")
    assert "adb not found" in result.error

    with patch(MODULE, side_effect=RuntimeError("adb failed")):
        result = bypass.bypass(SERIAL, method="ui-automation")
    assert result.error == "adb failed"


def test_ui_automation_reports_a_rejected_device_probe() -> None:
    """``adb: device offline`` must not be reported as shell access."""
    bypass = LockBypass()
    with patch(
        MODULE,
        return_value=MagicMock(returncode=1, stdout="", stderr="adb: device offline"),
    ):
        result = bypass.bypass(SERIAL, method="ui-automation")

    assert result.success is False
    assert result.error is not None
    assert "adb: device offline" in result.error
    assert "exited 1" in result.error


def test_ui_automation_reports_a_rejected_setting() -> None:
    """A ``settings put`` the device rejects cannot be a successful bypass."""
    bypass = LockBypass()
    responses = [
        MagicMock(returncode=0, stdout="uid=2000(shell)"),
        MagicMock(
            returncode=255,
            stdout="",
            stderr="Exception occurred while executing 'put': java.lang.SecurityException",
        ),
    ]
    with patch(MODULE, side_effect=responses):
        result = bypass.bypass(SERIAL, method="ui-automation")

    assert result.success is False
    assert result.error is not None
    assert "settings put global device_provisioned" in result.error
    assert "SecurityException" in result.error


def test_screenshot_and_backup_commands() -> None:
    bypass = LockBypass("adb")
    with patch(MODULE, return_value=MagicMock(returncode=0)) as run:
        screenshot = bypass.bypass(SERIAL, method="screenshot")
        backup = bypass.bypass(SERIAL, method="backup")
    assert screenshot.success is True
    assert screenshot.metadata["screenshot"] == f"{SERIAL}_lockscreen.png"
    assert backup.success is True
    assert backup.metadata["backup_file"] == f"{SERIAL}_backup.ab"
    assert run.call_count == 3


def test_screenshot_reports_a_failed_pull() -> None:
    bypass = LockBypass()
    responses = [
        MagicMock(returncode=0, stdout="", stderr=""),
        MagicMock(returncode=1, stdout="", stderr="adb: device offline"),
    ]
    with patch(MODULE, side_effect=responses):
        result = bypass.bypass(SERIAL, method="screenshot")

    assert result.success is False
    assert result.error is not None
    assert "adb: device offline" in result.error


def test_backup_reports_a_declined_confirmation() -> None:
    bypass = LockBypass()
    with patch(
        MODULE,
        return_value=MagicMock(returncode=1, stdout="", stderr="adb: backup cancelled"),
    ):
        result = bypass.bypass(SERIAL, method="backup")

    assert result.success is False
    assert result.error is not None
    assert "adb: backup cancelled" in result.error


def test_screenshot_backup_and_dispatch_failures() -> None:
    bypass = LockBypass()
    with patch(MODULE, side_effect=OSError("command failed")):
        assert bypass.bypass(SERIAL, method="screenshot").error == "command failed"
        assert bypass.bypass(SERIAL, method="backup").error == "command failed"

    failed = bypass.bypass(SERIAL, method="unsupported")
    assert failed.success is False
    assert "Unknown method" in failed.error


def test_dry_run_and_result_conversion() -> None:
    """A simulation establishes no access, and the conversion may not claim it.

    The dry-run result used to carry ``AccessLevel.SHELL``; any consumer that
    reads ``access_level`` (or ``shell_access``) without consulting metadata
    then reported a compromise that never happened. WPS and adb_tcp already map
    their simulations to ``AccessLevel.NONE`` (scan D-4).
    """
    bypass = LockBypass()
    result = bypass.bypass(SERIAL, method="backup", dry_run=True)
    assert result.success is True
    assert result.metadata["dry_run"] is True
    assert result.access_level is AccessLevel.NONE
    converted = bypass.to_exploit_result(result)
    assert converted.success is True
    assert converted.shell_access is False
    assert converted.metadata["method"] == "backup"
