import pathlib
import shlex

import pytest

from dfs.core.exceptions import DeviceError
from dfs.modules.apk.device_pull import pull_apk_from_device


class _FakeAdb:
    def __init__(self) -> None:
        self.shell_cmds: list[str] = []

    def shell(self, serial: str, cmd: str, timeout_s: float = 0.0) -> str:
        self.shell_cmds.append(cmd)
        if cmd.startswith("pm path "):
            return "package:/data/app/com.example/base.apk\n"
        return ""

    def pull(self, serial: str, remote: str, local: pathlib.Path, timeout_s: float = 0.0) -> None:
        local.write_bytes(b"apk-bytes")


class _FakeDevices:
    def __init__(self, *, root: bool) -> None:
        self._adb = _FakeAdb()
        self._root = root

    def shell(self, serial: str, cmd: str, timeout_s: float = 0.0) -> str:
        return self._adb.shell(serial, cmd, timeout_s=timeout_s)

    def pull(self, serial: str, remote: str, local: pathlib.Path, timeout_s: float = 0.0) -> None:
        return self._adb.pull(serial, remote, local, timeout_s=timeout_s)

    def has_root(self, serial: str) -> bool:
        return bool(self._root)


def test_pull_apk_from_device_pulls_directly_without_root() -> None:
    devices = _FakeDevices(root=False)
    p = pull_apk_from_device(devices, "SERIAL", "com.example")  # type: ignore[arg-type]
    try:
        assert p.exists()
        assert p.read_bytes() == b"apk-bytes"
        # A direct pull needs no su staging.
        assert "su -c" not in "\n".join(devices._adb.shell_cmds)
    finally:
        p.unlink(missing_ok=True)


def test_pull_apk_from_device_requires_root_when_direct_pull_fails() -> None:
    class _FailingDirectPull(_FakeAdb):
        def pull(
            self, serial: str, remote: str, local: pathlib.Path, timeout_s: float = 0.0
        ) -> None:
            raise DeviceError("adb: remote object does not exist")

    devices = _FakeDevices(root=False)
    devices._adb = _FailingDirectPull()
    with pytest.raises(DeviceError, match="no root available"):
        pull_apk_from_device(devices, "SERIAL", "com.example")  # type: ignore[arg-type]


def test_pull_apk_from_device_prefers_base_apk() -> None:
    class _SplitAdb(_FakeAdb):
        pulled_remote = ""

        def shell(self, serial: str, cmd: str, timeout_s: float = 0.0) -> str:
            self.shell_cmds.append(cmd)
            if cmd.startswith("pm path "):
                return (
                    "package:/data/app/com.example/split_config.arm64_v8a.apk\n"
                    "package:/data/app/com.example/base.apk\n"
                )
            return ""

        def pull(
            self, serial: str, remote: str, local: pathlib.Path, timeout_s: float = 0.0
        ) -> None:
            self.pulled_remote = remote
            local.write_bytes(b"apk-bytes")

    devices = _FakeDevices(root=False)
    devices._adb = _SplitAdb()
    p = pull_apk_from_device(devices, "SERIAL", "com.example")  # type: ignore[arg-type]
    try:
        assert devices._adb.pulled_remote.endswith("/base.apk")
    finally:
        p.unlink(missing_ok=True)


def test_pull_apk_from_device_pulls_file(tmp_path: pathlib.Path, monkeypatch) -> None:
    devices = _FakeDevices(root=True)
    monkeypatch.chdir(tmp_path)
    p = pull_apk_from_device(devices, "SERIAL", "com.example")  # type: ignore[arg-type]
    try:
        assert p.exists()
        assert p.read_bytes() == b"apk-bytes"
    finally:
        p.unlink(missing_ok=True)


def test_pull_apk_from_device_rejects_invalid_package_name() -> None:
    devices = _FakeDevices(root=True)
    with pytest.raises(DeviceError, match="Invalid Android package name"):
        pull_apk_from_device(devices, "SERIAL", "com.example;id")  # type: ignore[arg-type]


def test_pull_apk_from_device_quotes_remote_paths(tmp_path: pathlib.Path, monkeypatch) -> None:
    class _QuotedAdb(_FakeAdb):
        def shell(self, serial: str, cmd: str, timeout_s: float = 0.0) -> str:
            self.shell_cmds.append(cmd)
            if cmd.startswith("pm path "):
                return "package:/data/app/O'Neil/base.apk\n"
            return ""

        def pull(
            self, serial: str, remote: str, local: pathlib.Path, timeout_s: float = 0.0
        ) -> None:
            # Only the staged /sdcard copy is readable, forcing the root path.
            if remote.startswith("/sdcard/"):
                local.write_bytes(b"apk-bytes")
                return
            raise DeviceError("adb: remote object does not exist")

    devices = _FakeDevices(root=True)
    devices._adb = _QuotedAdb()
    monkeypatch.chdir(tmp_path)
    p = pull_apk_from_device(devices, "SERIAL", "com.example")  # type: ignore[arg-type]
    try:
        copy_commands = [c for c in devices._adb.shell_cmds if "cp --" in c]
        assert len(copy_commands) == 1
        # Parsed as the device shell then the su shell: the hostile package path
        # must arrive as one argument, not as shell syntax.
        inner = shlex.split(shlex.split(copy_commands[0])[2])
        assert inner[:3] == ["cp", "--", "/data/app/O'Neil/base.apk"]
        assert inner[3].startswith("/sdcard/dfs-com.example-")
        assert p.read_bytes() == b"apk-bytes"
    finally:
        p.unlink(missing_ok=True)


def test_pulled_apk_context_manager_removes_copy(monkeypatch, tmp_path: pathlib.Path) -> None:
    from dfs.modules.apk import device_pull

    pulled = tmp_path / "pulled.apk"

    def _fake_pull(_devices, _serial, _package, *, timeout_s: float = 180.0) -> pathlib.Path:
        pulled.write_bytes(b"apk-bytes")
        return pulled

    monkeypatch.setattr(device_pull, "pull_apk_from_device", _fake_pull)
    devices = _FakeDevices(root=False)

    with device_pull.pulled_apk(devices, "SERIAL", "com.example") as path:  # type: ignore[arg-type]
        assert path == pulled
        assert path.exists()

    assert not pulled.exists()


def test_pulled_apk_context_manager_removes_copy_on_error(
    monkeypatch, tmp_path: pathlib.Path
) -> None:
    from dfs.modules.apk import device_pull

    pulled = tmp_path / "pulled.apk"

    def _fake_pull(_devices, _serial, _package, *, timeout_s: float = 180.0) -> pathlib.Path:
        pulled.write_bytes(b"apk-bytes")
        return pulled

    monkeypatch.setattr(device_pull, "pull_apk_from_device", _fake_pull)
    devices = _FakeDevices(root=False)

    with pytest.raises(RuntimeError, match="scan failed"):
        with device_pull.pulled_apk(devices, "SERIAL", "com.example"):  # type: ignore[arg-type]
            raise RuntimeError("scan failed")

    assert not pulled.exists()


def test_pulled_apk_is_tracked_for_exit_cleanup(monkeypatch) -> None:
    from dfs.core import cleanup
    from dfs.modules.apk import device_pull

    devices = _FakeDevices(root=False)
    path = device_pull.pull_apk_from_device(devices, "SERIAL", "com.example")  # type: ignore[arg-type]
    try:
        assert "dfs-apkpull-" in path.name
        # A caller that forgets to delete it is still covered by cleanup_all().
        device_pull.discard_pulled_apk(path)
        assert not path.exists()
    finally:
        path.unlink(missing_ok=True)
    assert path not in cleanup._temp_paths


def test_cleanup_all_removes_registered_files(tmp_path: pathlib.Path) -> None:
    from dfs.core import cleanup

    temp_file = tmp_path / "leftover.apk"
    temp_file.write_bytes(b"apk-bytes")
    temp_dir = tmp_path / "leftover-dir"
    temp_dir.mkdir()
    (temp_dir / "inner.bin").write_bytes(b"data")

    cleanup.register_temp_path(temp_file)
    cleanup.register_temp_path(temp_dir)
    try:
        cleanup.cleanup_all()
    finally:
        cleanup.unregister_temp_path(temp_file)
        cleanup.unregister_temp_path(temp_dir)

    assert not temp_file.exists()
    assert not temp_dir.exists()


def test_ensure_readable_rejects_empty_copy(tmp_path: pathlib.Path) -> None:
    from dfs.modules.apk.device_pull import _ensure_readable

    empty = tmp_path / "empty.apk"
    empty.write_bytes(b"")
    with pytest.raises(DeviceError, match="empty"):
        _ensure_readable(empty)


def test_ensure_readable_reports_blocked_copy(monkeypatch, tmp_path: pathlib.Path) -> None:
    from dfs.modules.apk import device_pull

    target = tmp_path / "blocked.apk"
    target.write_bytes(b"apk-bytes")
    real_open = pathlib.Path.open

    def _blocked(self, *args, **kwargs):
        if self == target:
            raise OSError(22, "Invalid argument")
        return real_open(self, *args, **kwargs)

    monkeypatch.setattr(pathlib.Path, "open", _blocked)
    with pytest.raises(DeviceError, match="not readable"):
        device_pull._ensure_readable(target)


def test_pull_apk_reports_blocked_copy_and_cleans_up(monkeypatch) -> None:
    from dfs.modules.apk import device_pull

    devices = _FakeDevices(root=False)
    created: list[pathlib.Path] = []
    real_temp_path = device_pull._temporary_apk_path

    def _tracking_temp() -> pathlib.Path:
        path = real_temp_path()
        created.append(path)
        return path

    def _blocked(_path: pathlib.Path) -> None:
        raise DeviceError("Pulled APK is not readable (blocked by antivirus)")

    monkeypatch.setattr(device_pull, "_temporary_apk_path", _tracking_temp)
    monkeypatch.setattr(device_pull, "_ensure_readable", _blocked)

    with pytest.raises(DeviceError, match="not readable"):
        device_pull.pull_apk_from_device(devices, "SERIAL", "com.example")  # type: ignore[arg-type]

    # The reason survives alongside the root hint, and the temp copy is gone.
    assert created and not created[0].exists()
