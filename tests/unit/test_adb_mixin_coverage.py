"""Tests for dfs.core._adb_device_queries and _adb_operations mixins."""

from __future__ import annotations

import pathlib
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from dfs.core._adb_device_queries import AdbDeviceQueryMixin
from dfs.core._adb_operations import AdbOperationMixin
from dfs.core.exceptions import DeviceError, ExternalToolError

# ---------------------------------------------------------------------------
# Combined test client inheriting both mixins
# ---------------------------------------------------------------------------


class _TestClient(AdbDeviceQueryMixin, AdbOperationMixin):
    """Test client mixing in both ADB mixins with mock run/shell."""

    def __init__(self) -> None:
        self._log = SimpleNamespace(
            debug=lambda *a, **kw: None,
            info=lambda *a, **kw: None,
            warning=lambda *a, **kw: None,
        )
        self._shell_output = "ok"
        self._run_output = "ok"
        self._run_side_effect: Any = None
        self._shell_side_effect: Any = None
        self._shell_call_count = 0
        self._last_shell_cmd = ""
        self._last_run_args: list[str] = []

    def shell(self, serial: str, command: str, timeout_s: float = 10.0) -> str:
        self._shell_call_count += 1
        self._last_shell_cmd = command
        if self._shell_side_effect:
            raise self._shell_side_effect
        return self._shell_output

    def run(self, args: list[str], timeout_s: float = 30.0) -> str:
        self._last_run_args = args
        if self._run_side_effect:
            raise self._run_side_effect
        return self._run_output

    def list_devices(self) -> list[SimpleNamespace]:
        return [SimpleNamespace(serial="DEV001", state="device")]


# ---------------------------------------------------------------------------
# AdbDeviceQueryMixin tests
# ---------------------------------------------------------------------------


class TestHasSu:
    def test_has_su_true(self) -> None:
        client = _TestClient()
        client._shell_output = "0"
        assert client.has_su("DEV001") is True

    def test_has_su_false(self) -> None:
        client = _TestClient()
        client._shell_output = "1"
        assert client.has_su("DEV001") is False


class TestGetprop:
    def test_getprop_parses_output(self) -> None:
        client = _TestClient()
        client._shell_output = "[ro.build.version.release]: [13]\n[ro.product.model]: [Pixel 7]\n"
        props = client.getprop("DEV001")
        assert props["ro.build.version.release"] == "13"
        assert props["ro.product.model"] == "Pixel 7"

    def test_getprop_empty(self) -> None:
        client = _TestClient()
        client._shell_output = ""
        props = client.getprop("DEV001")
        assert props == {}

    def test_getprop_malformed_lines(self) -> None:
        client = _TestClient()
        client._shell_output = "not a prop\n[valid]: [yes]\n\n[also_valid]: []\n"
        props = client.getprop("DEV001")
        assert props == {"valid": "yes", "also_valid": ""}


class TestCheckAdbAuth:
    def test_authorized(self) -> None:
        client = _TestClient()
        client.list_devices = lambda: [SimpleNamespace(serial="DEV001", state="device")]
        result = client.check_adb_auth("DEV001")
        assert result["authorized"] is True
        assert result["shell_access"] is True

    def test_unauthorized(self) -> None:
        client = _TestClient()
        client.list_devices = lambda: [SimpleNamespace(serial="DEV001", state="unauthorized")]
        result = client.check_adb_auth("DEV001")
        assert result["unauthorized"] is True

    def test_offline(self) -> None:
        client = _TestClient()
        client.list_devices = lambda: [SimpleNamespace(serial="DEV001", state="offline")]
        result = client.check_adb_auth("DEV001")
        assert result["offline"] is True

    def test_not_found(self) -> None:
        client = _TestClient()
        client.list_devices = lambda: []
        result = client.check_adb_auth("UNKNOWN")
        assert result["authorized"] is False

    def test_shell_access_denied(self) -> None:
        client = _TestClient()
        client.list_devices = lambda: [SimpleNamespace(serial="DEV001", state="device")]
        client._shell_side_effect = ExternalToolError("denied")
        result = client.check_adb_auth("DEV001")
        assert result["shell_access"] is False

    def test_exception_handling(self) -> None:
        client = _TestClient()
        client.list_devices = MagicMock(side_effect=Exception("boom"))
        result = client.check_adb_auth("DEV001")
        assert result["error"] == "boom"


class TestCheckRoot:
    def test_has_root(self) -> None:
        client = _TestClient()
        client._shell_output = "uid=0(root) gid=0(root)"
        result = client.check_root("DEV001")
        assert result["has_root"] is True

    def test_no_root(self) -> None:
        client = _TestClient()
        client._shell_output = "uid=2000(shell)"
        result = client.check_root("DEV001")
        assert result["has_root"] is False

    def test_adb_root_success(self) -> None:
        client = _TestClient()
        # shell() called twice: has_su -> id. run() called once: adb root
        shell_outputs = ["uid=0(root)", "uid=0(root)"]
        shell_idx = [0]
        run_outputs = ["restarting adbd as root"]

        def smart_shell(serial, command, timeout_s=10.0):
            idx = shell_idx[0]
            shell_idx[0] += 1
            return shell_outputs[min(idx, len(shell_outputs) - 1)]

        def smart_run(args, timeout_s=30.0):
            return run_outputs[0]

        client.shell = smart_shell
        client.run = smart_run
        result = client.check_root("DEV001")
        assert result["has_adb_root"] is True

    def test_adb_root_already_root(self) -> None:
        client = _TestClient()
        shell_outputs = ["uid=0(root)", "uid=0(root)"]
        shell_idx = [0]

        def smart_shell(serial, command, timeout_s=10.0):
            idx = shell_idx[0]
            shell_idx[0] += 1
            return shell_outputs[min(idx, len(shell_outputs) - 1)]

        def smart_run(args, timeout_s=30.0):
            return "adbd is already running as root"

        client.shell = smart_shell
        client.run = smart_run
        result = client.check_root("DEV001")
        assert result["has_adb_root"] is True

    def test_adb_root_fails(self) -> None:
        client = _TestClient()
        shell_idx = [0]

        def smart_shell(serial, command, timeout_s=10.0):
            shell_idx[0] += 1
            return "uid=2000(shell)"

        def smart_run(args, timeout_s=30.0):
            raise ExternalToolError("not allowed")

        client.shell = smart_shell
        client.run = smart_run
        result = client.check_root("DEV001")
        assert result["has_adb_root"] is False

    def test_exception(self) -> None:
        client = _TestClient()
        client._shell_side_effect = Exception("broken")
        result = client.check_root("DEV001")
        assert result["error"] == "broken"


class TestGetDeviceInfo:
    def test_full_info(self) -> None:
        client = _TestClient()
        props = (
            "[ro.build.version.release]: [13]\n"
            "[ro.build.version.sdk]: [33]\n"
            "[ro.build.fingerprint]: [google/oriole/oriole:13/TP1A.220905.004/9023545:user/release-keys]\n"
            "[ro.product.model]: [Pixel 6]\n"
            "[ro.product.manufacturer]: [Google]\n"
            "[ro.product.device]: [oriole]\n"
            "[ro.product.name]: [oriole]\n"
            "[ro.product.brand]: [google]\n"
            "[ro.build.version.security_patch]: [2023-01-05]\n"
            "[ro.secure]: [1]\n"
            "[ro.debuggable]: [0]\n"
            "[ro.build.type]: [user]\n"
            "[ro.build.tags]: [release-keys]\n"
        )

        def smart_shell(serial, command, timeout_s=10.0):
            # Route by command content, not sequential index
            if command == "getprop":
                return props
            if command == "id":
                return "uid=2000(shell)"
            if command.startswith("command -v su"):
                return "1"  # no su
            if command.startswith("ip addr"):
                return "inet 192.0.2.100/24"
            return ""

        def smart_run(args, timeout_s=30.0):
            return "adbd is already running as root"

        client.shell = smart_shell
        client.run = smart_run
        info = client.get_device_info("DEV001")
        assert info["android_version"] == "13"
        assert info["sdk_version"] == "33"
        assert info["model"] == "Pixel 6"
        assert info["manufacturer"] == "Google"
        assert info["ip_address"] == "192.0.2.100"

    def test_exception_handling(self) -> None:
        client = _TestClient()
        client._shell_side_effect = Exception("adb broken")
        info = client.get_device_info("DEV001")
        assert "error" in info


class TestListPackages:
    def test_all_packages(self) -> None:
        client = _TestClient()
        client._run_output = "package:com.example.app\npackage:com.android.settings\n"
        packages = client.list_packages("DEV001", filter_type="all")
        assert "com.example.app" in packages
        assert len(packages) == 2

    def test_third_party(self) -> None:
        client = _TestClient()
        client._run_output = "package:com.example.app\n"
        packages = client.list_packages("DEV001", filter_type="third-party")
        assert len(packages) == 1

    def test_system_packages(self) -> None:
        client = _TestClient()
        client._run_output = "package:com.android.settings\n"
        packages = client.list_packages("DEV001", filter_type="system")
        assert len(packages) == 1

    def test_enabled_packages(self) -> None:
        client = _TestClient()
        client._run_output = "package:com.example.enabled\n"
        packages = client.list_packages("DEV001", filter_type="enabled")
        assert len(packages) == 1

    def test_disabled_packages(self) -> None:
        client = _TestClient()
        client._run_output = "package:com.example.disabled\n"
        packages = client.list_packages("DEV001", filter_type="disabled")
        assert len(packages) == 1

    def test_empty_serial(self) -> None:
        client = _TestClient()
        with pytest.raises(DeviceError, match="Missing device serial"):
            client.list_packages("", filter_type="all")


class TestGetPackageInfo:
    def test_parses_package_info(self) -> None:
        client = _TestClient()
        client._shell_output = (
            "versionName=1.0.0\n"
            "versionCode=42\n"
            "dataDir=/data/data/com.example.app\n"
            "sourceDir=/data/app/com.example.app/base.apk\n"
            "primaryCpuAbi=arm64-v8a\n"
            "targetSdk=33\n"
        )
        info = client.get_package_info("DEV001", "com.example.app")
        assert info["version_name"] == "1.0.0"
        assert info["version_code"] == 42
        assert info["data_dir"] == "/data/data/com.example.app"
        assert info["apk_path"] == "/data/app/com.example.app/base.apk"
        assert info["abi"] == "arm64-v8a"
        assert info["target_sdk"] == 33

    def test_debuggable_package(self) -> None:
        client = _TestClient()
        client._shell_output = "debuggable=true\n"
        info = client.get_package_info("DEV001", "com.example.app")
        assert info["is_debuggable"] is True

    def test_empty_serial(self) -> None:
        client = _TestClient()
        with pytest.raises(DeviceError, match="Missing device serial"):
            client.get_package_info("", "com.example.app")

    def test_exception_handling(self) -> None:
        client = _TestClient()
        client._shell_side_effect = Exception("package error")
        info = client.get_package_info("DEV001", "com.example.app")
        assert "error" in info


# ---------------------------------------------------------------------------
# AdbOperationMixin tests
# ---------------------------------------------------------------------------


class TestDisconnect:
    def test_disconnect(self) -> None:
        client = _TestClient()
        client._run_output = "disconnected"
        result = client.disconnect("192.0.2.1:5555")
        assert result == "disconnected"


class TestTcpPort:
    def test_tcp_port(self) -> None:
        client = _TestClient()
        client._run_output = "restarting in TCP mode port: 5555"
        result = client.tcp_port("DEV001", port=5555)
        assert "5555" in result

    def test_tcp_port_empty_serial(self) -> None:
        client = _TestClient()
        with pytest.raises(DeviceError, match="Missing device serial"):
            client.tcp_port("")


class TestIsTcpDevice:
    def test_tcp_ip_port(self) -> None:
        client = _TestClient()
        assert client.is_tcp_device("192.0.2.1:5555") is True

    def test_usb_serial(self) -> None:
        client = _TestClient()
        assert client.is_tcp_device("SERIAL123") is False

    def test_empty(self) -> None:
        client = _TestClient()
        assert client.is_tcp_device("") is False

    def test_ip_only(self) -> None:
        client = _TestClient()
        assert client.is_tcp_device("192.0.2.1") is False


class TestPullDirectory:
    def test_pull_directory_success(self, tmp_path: pathlib.Path) -> None:
        client = _TestClient()
        local = tmp_path / "local"
        result = client.pull_directory("DEV001", "/sdcard/data", local)
        assert result is True
        assert local.exists()

    def test_pull_directory_failure(self, tmp_path: pathlib.Path) -> None:
        client = _TestClient()
        client._run_side_effect = ExternalToolError("pull failed")
        result = client.pull_directory("DEV001", "/sdcard/data", tmp_path / "local")
        assert result is False

    def test_pull_directory_empty_serial(self, tmp_path: pathlib.Path) -> None:
        client = _TestClient()
        with pytest.raises(DeviceError, match="Missing device serial"):
            client.pull_directory("", "/sdcard/data", tmp_path / "local")


class TestPushDirectory:
    def test_push_directory_success(self, tmp_path: pathlib.Path) -> None:
        client = _TestClient()
        local = tmp_path / "src"
        local.mkdir()
        result = client.push_directory("DEV001", local, "/sdcard/data")
        assert result is True

    def test_push_directory_missing_local(self, tmp_path: pathlib.Path) -> None:
        client = _TestClient()
        with pytest.raises(DeviceError, match="Local directory does not exist"):
            client.push_directory("DEV001", tmp_path / "nonexistent", "/sdcard/data")

    def test_push_directory_empty_serial(self, tmp_path: pathlib.Path) -> None:
        client = _TestClient()
        local = tmp_path / "src"
        local.mkdir()
        with pytest.raises(DeviceError, match="Missing device serial"):
            client.push_directory("", local, "/sdcard/data")

    def test_push_directory_failure(self, tmp_path: pathlib.Path) -> None:
        client = _TestClient()
        local = tmp_path / "src"
        local.mkdir()
        client._run_side_effect = ExternalToolError("push failed")
        result = client.push_directory("DEV001", local, "/sdcard/data")
        assert result is False


class TestBackup:
    def test_backup_all_no_file(self, tmp_path: pathlib.Path) -> None:
        client = _TestClient()
        output = tmp_path / "backup.ab"
        result = client.backup("DEV001", output)
        assert result is False

    def test_backup_all_with_file(self, tmp_path: pathlib.Path) -> None:
        client = _TestClient()
        output = tmp_path / "backup.ab"
        output.write_bytes(b"backup data")
        result = client.backup("DEV001", output)
        assert result is True

    def test_backup_specific_packages(self, tmp_path: pathlib.Path) -> None:
        client = _TestClient()
        output = tmp_path / "backup.ab"
        result = client.backup("DEV001", output, packages=["com.example.app"])
        assert isinstance(result, bool)

    def test_backup_no_apk(self, tmp_path: pathlib.Path) -> None:
        client = _TestClient()
        output = tmp_path / "backup.ab"
        output.write_bytes(b"data")
        result = client.backup("DEV001", output, include_apk=False)
        assert isinstance(result, bool)

    def test_backup_no_shared(self, tmp_path: pathlib.Path) -> None:
        client = _TestClient()
        output = tmp_path / "backup.ab"
        output.write_bytes(b"data")
        result = client.backup("DEV001", output, include_shared=False)
        assert isinstance(result, bool)

    def test_backup_empty_serial(self, tmp_path: pathlib.Path) -> None:
        client = _TestClient()
        with pytest.raises(DeviceError, match="Missing device serial"):
            client.backup("", tmp_path / "backup.ab")

    def test_backup_exception(self, tmp_path: pathlib.Path) -> None:
        client = _TestClient()
        output = tmp_path / "backup.ab"
        client._run_side_effect = ExternalToolError("backup failed")
        result = client.backup("DEV001", output)
        assert result is False


class TestRestore:
    def test_restore(self, tmp_path: pathlib.Path) -> None:
        client = _TestClient()
        client._run_output = "Backup completed"
        backup = tmp_path / "backup.ab"
        backup.write_bytes(b"backup data")
        result = client.restore("DEV001", backup)
        assert result == "Backup completed"

    def test_restore_missing_file(self, tmp_path: pathlib.Path) -> None:
        client = _TestClient()
        with pytest.raises(DeviceError, match="Backup file does not exist"):
            client.restore("DEV001", tmp_path / "nonexistent.ab")

    def test_restore_empty_serial(self, tmp_path: pathlib.Path) -> None:
        client = _TestClient()
        backup = tmp_path / "backup.ab"
        backup.write_bytes(b"data")
        with pytest.raises(DeviceError, match="Missing device serial"):
            client.restore("", backup)
