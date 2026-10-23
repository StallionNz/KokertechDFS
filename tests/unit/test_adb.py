import os
import pathlib
import subprocess

import pytest

from dfs.core.adb import AdbClient
from dfs.core.console import NO_CONSOLE_FLAG
from dfs.core.exceptions import ExternalToolError


def test_list_devices_parses_output(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(
            args=args,
            returncode=0,
            stdout=(
                "List of devices attached\n"
                "emulator-5554\tdevice product:sdk_gphone64_arm64 model:sdk_gphone64_arm64 device:emu64a transport_id:1\n"
            ),
            stderr="",
        )

    monkeypatch.setattr(subprocess, "run", fake_run)
    adb = AdbClient(adb_path="adb")
    devices = adb.list_devices()
    assert len(devices) == 1
    assert devices[0].serial == "emulator-5554"
    assert devices[0].state == "device"
    assert devices[0].model == "sdk_gphone64_arm64"


def test_run_hides_console_window(monkeypatch: pytest.MonkeyPatch) -> None:
    """adb is spawned without flashing a console window.

    A windowed GUI app that spawns console-subsystem adb.exe without
    CREATE_NO_WINDOW pops a console window on every device poll.
    """
    captured = {}

    def fake_run(cmd, **kwargs):
        captured.update(kwargs)
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    AdbClient(adb_path="adb").run(["devices", "-l"])

    if os.name == "nt":
        assert captured["creationflags"] == subprocess.CREATE_NO_WINDOW
        assert NO_CONSOLE_FLAG == subprocess.CREATE_NO_WINDOW
    else:
        assert captured["creationflags"] == 0
        assert NO_CONSOLE_FLAG == 0


def test_run_decodes_output_as_utf8_with_replacement(monkeypatch: pytest.MonkeyPatch) -> None:
    """adb stdout must decode as UTF-8 even on a cp1252 locale.

    Device data routinely contains non-ASCII (SMS bodies, contact names).
    Without an explicit encoding, subprocess uses the locale codec, the
    reader thread dies on a UnicodeDecodeError, and stdout silently
    arrives as None — which surfaced as empty forensic datasets.
    """
    captured: dict[str, object] = {}

    def fake_run(cmd, **kwargs):
        captured.update(kwargs)
        return subprocess.CompletedProcess(
            args=cmd, returncode=0, stdout="caf\u00e9 \u2713\n", stderr=""
        )

    monkeypatch.setattr(subprocess, "run", fake_run)
    out = AdbClient(adb_path="adb").run(["shell", "echo"])

    assert captured["encoding"] == "utf-8"
    assert captured["errors"] == "replace"
    assert "caf\u00e9" in out


def test_run_raises_on_nonzero_returncode(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(args=args, returncode=1, stdout="", stderr="boom")

    monkeypatch.setattr(subprocess, "run", fake_run)
    adb = AdbClient(adb_path="adb")
    with pytest.raises(ExternalToolError):
        adb.run(["devices"])


def _adb_that_writes(cmd: list[str], content: bytes, *, returncode: int = 0) -> None:
    """Model adb writing its payload into the destination it was handed."""
    destination = pathlib.Path(cmd[-1])
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(content)


def test_pull_and_push_call_adb(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        if "pull" in cmd:
            _adb_that_writes(cmd, b"pulled")
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    adb = AdbClient(adb_path="adb")
    local = tmp_path / "a.bin"
    local.write_bytes(b"x")
    adb.push("serial1", local, "/sdcard/a.bin")
    adb.pull("serial1", "/sdcard/a.bin", tmp_path / "b.bin")

    assert any("push" in c for c in calls[0])
    assert any("pull" in c for c in calls[1])


def test_a_completed_pull_publishes_the_file_and_no_partial(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    """The destination appears only once the transfer finished."""
    destination = tmp_path / "evidence" / "app.db"

    def fake_run(cmd, **kwargs):
        _adb_that_writes(cmd, b"SQLite format 3\x00complete")
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    AdbClient(adb_path="adb").pull("serial1", "/data/app.db", destination)

    assert destination.read_bytes() == b"SQLite format 3\x00complete"
    assert sorted(path.name for path in destination.parent.iterdir()) == ["app.db"]


def test_a_failed_pull_leaves_no_truncated_file_behind(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    """adb writes straight into its destination, so a failed transfer used to
    leave half a database at the artifact path; a caller that checks exists()
    and a non-zero size cannot tell that from a complete acquisition."""
    destination = tmp_path / "evidence" / "app.db"

    def fake_run(cmd, **kwargs):
        _adb_that_writes(cmd, b"SQLite format 3\x00" + b"\x00" * 8)
        return subprocess.CompletedProcess(
            args=cmd,
            returncode=1,
            stdout="",
            stderr="adb: error: failed to copy '/data/app.db' to '...': closed",
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    with pytest.raises(ExternalToolError):
        AdbClient(adb_path="adb").pull("serial1", "/data/app.db", destination)

    assert not destination.exists()
    assert list(destination.parent.iterdir()) == []


def test_a_timed_out_pull_leaves_no_truncated_file_behind(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    """A timeout kills adb mid-copy, which is the truncation case."""
    destination = tmp_path / "evidence" / "app.db"

    def fake_run(cmd, **kwargs):
        _adb_that_writes(cmd, b"SQLite format 3\x00" + b"\x00" * 8)
        raise subprocess.TimeoutExpired(cmd, kwargs["timeout"])

    monkeypatch.setattr(subprocess, "run", fake_run)

    with pytest.raises(ExternalToolError):
        AdbClient(adb_path="adb").pull("serial1", "/data/app.db", destination)

    assert not destination.exists()
    assert list(destination.parent.iterdir()) == []


def test_a_pull_that_reports_success_without_a_file_is_a_failure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    """A zero exit code is not a file: it must not pass for an acquisition."""
    destination = tmp_path / "evidence" / "app.db"

    def fake_run(cmd, **kwargs):
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)

    with pytest.raises(ExternalToolError):
        AdbClient(adb_path="adb").pull("serial1", "/data/app.db", destination)

    assert not destination.exists()


def test_has_su_parses_exit_code(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(cmd, **kwargs):
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="0\n", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    adb = AdbClient(adb_path="adb")
    assert adb.has_su("serial1") is True
