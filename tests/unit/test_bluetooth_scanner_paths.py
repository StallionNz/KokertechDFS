"""Deterministic coverage for Bluetooth scanner paths."""

import subprocess
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from dfs.modules.exploitation.bluetooth.scanner import BluetoothDevice, BluetoothScanner
from dfs.modules.exploitation.target import DeviceType, ExploitPotential, VectorType

ADDRESS = "00:11:22:33:44:55"


def test_ble_scan_callback_builds_device() -> None:
    scanner = BluetoothScanner()
    bleak = SimpleNamespace()
    backend = AsyncMock()

    class FakeBleakScanner:
        def __init__(self, callback):
            self.callback = callback

        async def start(self):
            self.callback(
                SimpleNamespace(address=ADDRESS, name=None),
                SimpleNamespace(rssi=0, service_uuids=["service"], manufacturer_data={1: b"x"}),
            )

        async def stop(self):
            return None

    bleak.BleakScanner = FakeBleakScanner
    scanner._ble_available = True
    with patch.dict("sys.modules", {"bleak": bleak}), patch("asyncio.sleep", backend):
        devices = scanner._scan_ble(0)

    assert len(devices) == 1
    assert devices[0].name == "Unknown"
    assert devices[0].rssi == -100
    assert devices[0].device_type == "ble"


def test_ble_scan_import_and_runtime_failures() -> None:
    scanner = BluetoothScanner()
    with patch.dict("sys.modules", {"bleak": None}):
        assert scanner._scan_ble(0) == []

    bleak = SimpleNamespace(BleakScanner=MagicMock(side_effect=RuntimeError("adapter")))
    with patch.dict("sys.modules", {"bleak": bleak}):
        assert scanner._scan_ble(0) == []


def test_classic_pybluez_and_import_fallback() -> None:
    scanner = BluetoothScanner()
    bluetooth = SimpleNamespace(
        discover_devices=MagicMock(
            return_value=[(ADDRESS, "Phone", 123), ("AA:BB:CC:DD:EE:FF", None, 456)]
        )
    )
    with patch.dict("sys.modules", {"bluetooth": bluetooth}):
        devices = scanner._scan_classic(2)
    assert [device.name for device in devices] == ["Phone", "Unknown"]
    assert devices[0].manufacturer_data["device_class"] == 123

    with (
        patch.dict("sys.modules", {"bluetooth": None}),
        patch.object(
            scanner, "_scan_classic_system", return_value=[BluetoothDevice(ADDRESS)]
        ) as fallback,
    ):
        devices = scanner._scan_classic(2)
    assert len(devices) == 1
    fallback.assert_called_once_with(2)


def test_classic_scan_errors_return_empty() -> None:
    bluetooth = SimpleNamespace(discover_devices=MagicMock(side_effect=OSError("adapter")))
    with patch.dict("sys.modules", {"bluetooth": bluetooth}):
        assert BluetoothScanner()._scan_classic(1) == []


def test_system_scan_uses_btmgmt_and_hcitool_fallback() -> None:
    scanner = BluetoothScanner()
    btmgmt = MagicMock(stdout=f"{ADDRESS} Phone\ninvalid\n", returncode=0)
    with patch("subprocess.run", return_value=btmgmt):
        devices = scanner._scan_classic_system(1)
    assert len(devices) == 1
    assert devices[0].name == "Phone"

    hcitool = MagicMock(stdout=f"Scanning ...\n\t{ADDRESS}\tHeadset\n", returncode=0)
    with patch(
        "subprocess.run",
        side_effect=[subprocess.TimeoutExpired("btmgmt", 1), hcitool],
    ):
        devices = scanner._scan_classic_system(1)
    assert devices[0].name == "Headset"


def test_system_scan_tool_failures_are_safe() -> None:
    scanner = BluetoothScanner()
    with patch(
        "subprocess.run",
        side_effect=[FileNotFoundError(), subprocess.TimeoutExpired("hcitool", 1)],
    ):
        assert scanner._scan_classic_system(1) == []


def test_scan_combines_modes_and_converts_device_types() -> None:
    scanner = BluetoothScanner()
    scanner._ble_available = False
    devices = [
        BluetoothDevice(ADDRESS, "Android Phone", "classic"),
        BluetoothDevice("AA:BB:CC:DD:EE:FF", "Living Room TV", "ble"),
        BluetoothDevice("11:22:33:44:55:66", "Car Audio", "classic"),
        BluetoothDevice("22:33:44:55:66:77", "Smart Watch", "classic"),
    ]
    with patch.object(scanner, "_scan_classic", return_value=devices[:1]):
        result = scanner.scan(classic=True, ble=False, duration_s=0)
    assert len(result.targets) == 1
    target = result.targets[0]
    assert target.device_type is DeviceType.PHONE
    assert target.connection_vectors[0].vector_type is VectorType.BLUETOOTH_CLASSIC
    assert target.connection_vectors[0].exploit_potential is ExploitPotential.HIGH

    targets = scanner._devices_to_targets(devices)
    assert targets[1].device_type is DeviceType.TV
    assert targets[2].device_type is DeviceType.AUTO
    assert targets[3].device_type is DeviceType.WEARABLE
    assert scanner._check_known_vulnerabilities(BluetoothDevice(ADDRESS, "Unknown", "ble")) == []


def test_scan_ble_unavailable_and_support_check() -> None:
    scanner = BluetoothScanner()
    scanner._ble_available = False
    with patch.object(scanner, "_scan_classic", return_value=[]):
        result = scanner.scan(classic=False, ble=True, duration_s=0)
    assert result.metadata["ble_available"] is False
    with patch.dict("sys.modules", {"bleak": None}):
        assert scanner._check_ble_support() is False
