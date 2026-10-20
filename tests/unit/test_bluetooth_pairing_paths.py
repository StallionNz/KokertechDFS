"""Deterministic coverage for Bluetooth pairing operations."""

import subprocess
from unittest.mock import MagicMock, patch

from dfs.modules.exploitation.bluetooth.pairing import (
    DEFAULT_PINS,
    PairingManager,
    PairingMethod,
    PairingState,
)

TARGET = "00:11:22:33:44:55"


def test_pair_just_works_success_and_failure() -> None:
    manager = PairingManager("bluetoothctl")
    responses = [MagicMock(returncode=0), MagicMock(stdout="Pairing successful", stderr="")]
    with patch("dfs.modules.exploitation.bluetooth.pairing.subprocess.run", side_effect=responses):
        result = manager.pair(TARGET, method=PairingMethod.JUST_WORKS)
    assert result.success is True
    assert manager._paired_devices[TARGET]["method"] == "just_works"

    with patch(
        "dfs.modules.exploitation.bluetooth.pairing.subprocess.run",
        side_effect=[MagicMock(), MagicMock(stdout="failed", stderr="rejected")],
    ):
        result = manager.pair(TARGET, method=PairingMethod.JUST_WORKS)
    assert result.success is False
    assert result.error == "rejected"


def test_pair_pin_passkey_and_tool_errors() -> None:
    manager = PairingManager()
    responses = [MagicMock(), MagicMock(stdout="Device paired", stderr="")]
    with patch(
        "dfs.modules.exploitation.bluetooth.pairing.subprocess.run", side_effect=responses
    ) as run:
        result = manager.pair(TARGET, pin="1234", method=PairingMethod.LEGACY)
    assert result.success is True
    assert result.pin_used == "1234"
    assert run.call_args_list[1].kwargs["input"] == "1234\n"

    result = manager.pair(TARGET, method=PairingMethod.PASSKEY)
    assert result.state is PairingState.FAILED
    assert "user interaction" in result.error

    with patch(
        "dfs.modules.exploitation.bluetooth.pairing.subprocess.run",
        side_effect=FileNotFoundError(),
    ):
        result = manager.pair(TARGET)
    assert result.state is PairingState.FAILED
    assert "bluetoothctl not found" in result.error


def test_pair_timeouts_and_dry_run() -> None:
    manager = PairingManager()
    with patch(
        "dfs.modules.exploitation.bluetooth.pairing.subprocess.run",
        side_effect=subprocess.TimeoutExpired("bluetoothctl", 1),
    ):
        result = manager.pair(TARGET, method=PairingMethod.JUST_WORKS)
    assert result.state is PairingState.TIMEOUT

    dry = manager.pair(TARGET, pin="0000", method=PairingMethod.LEGACY, dry_run=True)
    assert dry.success is True
    assert dry.pin_used == "0000"


def test_unpair_is_paired_and_list_devices() -> None:
    manager = PairingManager()
    manager._paired_devices[TARGET] = {"method": "legacy"}
    with patch(
        "dfs.modules.exploitation.bluetooth.pairing.subprocess.run",
        return_value=MagicMock(returncode=0, stdout="Device has been removed"),
    ):
        assert manager.unpair(TARGET) is True
    assert TARGET not in manager._paired_devices

    with patch(
        "dfs.modules.exploitation.bluetooth.pairing.subprocess.run",
        return_value=MagicMock(stdout=f"Device {TARGET} Phone\nDevice AA:BB:CC:DD:EE:FF Headset"),
    ):
        assert manager.is_paired(TARGET) is True
        devices = manager.list_paired_devices()
    assert [device["name"] for device in devices] == ["Phone", "Headset"]

    with patch(
        "dfs.modules.exploitation.bluetooth.pairing.subprocess.run",
        side_effect=OSError(),
    ):
        assert manager.is_paired(TARGET) is False
        assert manager.list_paired_devices() == []
        assert manager.unpair(TARGET) is False


def test_brute_force_success_failure_timeout_and_trust() -> None:
    manager = PairingManager()
    successful_pair = MagicMock(success=True, metadata={})
    with patch.object(manager, "pair", return_value=successful_pair) as pair:
        result = manager.brute_force_pin(TARGET, pins=["1111", "2222"])
    assert result.success is True
    assert result.pin_used == "1111"
    assert result.metadata["brute_forced"] is True
    pair.assert_called_once()

    with patch.object(manager, "pair", return_value=MagicMock(success=False)):
        result = manager.brute_force_pin(TARGET, pins=["1111"])
    assert result.state is PairingState.FAILED
    assert result.error == "No valid PIN found"

    with patch("dfs.modules.exploitation.bluetooth.pairing.time.time", side_effect=[0, 2, 2]):
        result = manager.brute_force_pin(TARGET, pins=DEFAULT_PINS, timeout_s=1)
    assert result.state is PairingState.TIMEOUT

    with patch(
        "dfs.modules.exploitation.bluetooth.pairing.subprocess.run",
        return_value=MagicMock(returncode=0),
    ):
        assert manager.trust_device(TARGET) is True
        assert manager.untrust_device(TARGET) is True
        assert manager.trust_device(TARGET, dry_run=True) is True
        assert manager.untrust_device(TARGET, dry_run=True) is True

    with patch(
        "dfs.modules.exploitation.bluetooth.pairing.subprocess.run",
        side_effect=OSError(),
    ):
        assert manager.trust_device(TARGET) is False
        assert manager.untrust_device(TARGET) is False
