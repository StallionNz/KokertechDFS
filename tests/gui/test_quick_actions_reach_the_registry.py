"""The device panel's three quick actions, dispatched through the real registry.

They sent ``device.screenshot``, ``device.logcat`` and ``device.reboot`` to a
registry that implemented only ``device.connect`` / ``.info`` / ``.list`` /
``.shell``, so every press answered ``Unsupported action``. The GUI suite could
not see it because it drove a fake callback that returned ``{"ok": True}`` for
anything; these tests build the callback the window is actually given in the
shipped app — ``build_tui_callback`` — over a fake device layer.

The rest of the finding is visibility: a run registered no job row, the busy
indicator had no caller, and the failure banner erased itself after 3 s. Each of
those has an assertion here.
"""

from __future__ import annotations

import json
import pathlib
import threading
import time
import types

import pytest
from shiboken6 import delete

from dfs.core.case import create_case_workspace, load_case_manifest
from dfs_headless_cli.actions import build_default_registry
from dfs_headless_cli.tui_callback import _HANDLERS, build_tui_callback
from kokertechdfs.ui.main_window import MainWindow

pytestmark = pytest.mark.gui

SERIAL = "SERIAL-1"
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


class _FakeDevices:
    """The device layer the handlers see, with no adb and no device."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, ...]] = []
        self.shell_error: str | None = None
        self.pull_gate: threading.Event | None = None

    def shell(self, serial: str, command: str, timeout_s: float = 30.0) -> str:
        self.calls.append(("shell", serial, command))
        if self.shell_error is not None:
            raise RuntimeError(self.shell_error)
        if command.startswith("logcat"):
            return "01-01 00:00:00.000 I/dfs: line one\n01-01 00:00:01.000 I/dfs: line two\n"
        return ""

    def pull(self, serial: str, remote_path: str, local_path: pathlib.Path, **_: object) -> None:
        self.calls.append(("pull", serial, remote_path, str(local_path)))
        if self.pull_gate is not None:
            self.pull_gate.wait(5)
        local_path = pathlib.Path(local_path)
        local_path.parent.mkdir(parents=True, exist_ok=True)
        local_path.write_bytes(PNG_BYTES)


def _callback(devices: _FakeDevices):
    return build_tui_callback(types.SimpleNamespace(devices=devices))


def _window(qapp, devices: _FakeDevices) -> MainWindow:
    return MainWindow(catalog={"modules": []}, callback=_callback(devices))


def _destroy(window: MainWindow, qapp) -> None:
    """Tear the window down deterministically (see test_main_window_job_runs)."""
    window.shutdown()
    window.close()
    window.deleteLater()
    qapp.processEvents()
    delete(window)


def _wait_for(qapp, predicate, timeout: float = 8.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        qapp.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    qapp.processEvents()
    return predicate()


def _jobs(window: MainWindow) -> list:
    return list(window._job_monitor_dock.monitor._jobs.values())


def test_the_registry_implements_the_three_quick_action_ids() -> None:
    """The ids are discovered from the handler source, not promised in a doc."""
    registry = build_default_registry(_HANDLERS, cb=__import__("dfs_headless_cli.tui_callback"))
    ids = {action.id for action in registry.actions()}

    assert {"device.screenshot", "device.logcat", "device.reboot"} <= ids


def test_shot_takes_a_screenshot_and_names_the_file(tmp_path: pathlib.Path) -> None:
    """`screencap` writes on the device; the PNG reaches the operator's path."""
    devices = _FakeDevices()
    callback = _callback(devices)
    target = tmp_path / "shots" / "shot.png"

    result = callback("device.screenshot", {"serial": SERIAL, "output_path": str(target)})

    assert result["ok"], result
    assert target.read_bytes() == PNG_BYTES
    assert result["message"] == f"Screenshot saved to {target}"
    commands = [call[2] for call in devices.calls if call[0] == "shell"]
    assert any(command.startswith("screencap -p ") for command in commands)
    assert any(command.startswith("rm -f ") for command in commands)


def test_shot_into_a_case_files_the_png_as_an_artifact(tmp_path: pathlib.Path) -> None:
    case_dir = create_case_workspace(
        case_dir=tmp_path / "case-a", case_id="CASE-A", examiner="tester", title="Case A"
    )
    devices = _FakeDevices()

    result = _callback(devices)("device.screenshot", {"serial": SERIAL, "case_dir": str(case_dir)})

    assert result["ok"], result
    written = pathlib.Path(json.loads(result["data_json"])["path"])
    assert written.parent == (case_dir / "evidence").resolve() or (
        written.parent == case_dir / "evidence"
    )
    manifest = load_case_manifest(case_dir)
    assert any(artifact.category == "device-screenshot" for artifact in manifest.artifacts)


def test_a_quick_action_registers_a_job_row_and_clears_the_busy_state(qapp) -> None:
    devices = _FakeDevices()
    window = _window(qapp, devices)
    try:
        window._handle_device_quick_action("logcat", SERIAL)

        assert _wait_for(qapp, lambda: window._device_panel._quick_actions_widget.isEnabled()), (
            "the quick action never completed"
        )
        jobs = _jobs(window)
        assert jobs, "the job monitor never received a row for a quick action"
        assert jobs[0].action_id == "device.logcat"
        assert jobs[0].status == "completed"
        assert window._status_bar._busy_label.text() == "", "the busy indicator was left on"
        text = window._status_bar._msg_label.text()
        assert "Logcat snapshot written to" in text
        assert str(pathlib.Path.home()) in text
    finally:
        _destroy(window, qapp)


def test_the_busy_indicator_is_set_for_the_whole_run(qapp) -> None:
    devices = _FakeDevices()
    devices.pull_gate = threading.Event()
    window = _window(qapp, devices)
    try:
        window._handle_device_quick_action("screenshot", SERIAL)

        assert window._status_bar._busy_label.text() == "⏳"
        devices.pull_gate.set()
        assert _wait_for(qapp, lambda: window._device_panel._quick_actions_widget.isEnabled())
        assert window._status_bar._busy_label.text() == ""
    finally:
        if devices.pull_gate is not None:
            devices.pull_gate.set()
        _destroy(window, qapp)


def test_a_failed_quick_action_stays_on_screen_and_names_the_error(qapp) -> None:
    """A 3 s banner erased the only record of a dead action before it was read."""
    devices = _FakeDevices()
    devices.shell_error = "device offline"
    window = _window(qapp, devices)
    try:
        window._handle_device_quick_action("logcat", SERIAL)

        assert _wait_for(qapp, lambda: window._device_panel._quick_actions_widget.isEnabled())
        text = window._status_bar._msg_label.text()
        assert text.startswith("Logcat failed:")
        assert "device offline" in text
        assert window._status_bar._message_timer.isActive() is False, (
            "the failure banner still expires on its own"
        )
        jobs = _jobs(window)
        assert jobs and jobs[0].status != "completed"
    finally:
        _destroy(window, qapp)


def test_shell_failures_are_reported_for_every_quick_action(tmp_path: pathlib.Path) -> None:
    devices = _FakeDevices()
    devices.shell_error = "no devices/emulators found"
    callback = _callback(devices)

    shot = callback(
        "device.screenshot",
        {"serial": SERIAL, "output_path": str(tmp_path / "shot.png")},
    )
    log = callback("device.logcat", {"serial": SERIAL, "output_path": str(tmp_path / "log.txt")})
    reboot = callback("device.reboot", {"serial": SERIAL, "target": "bootloader"})

    for result in (shot, log, reboot):
        assert result["ok"] is False, result
        assert "no devices/emulators found" in result["error"]
    assert (tmp_path / "shot.png").exists() is False
    assert (tmp_path / "log.txt").exists() is False


def test_a_reboot_is_dispatched_only_after_the_panel_confirms(qapp, monkeypatch) -> None:
    from PySide6.QtWidgets import QMessageBox

    devices = _FakeDevices()
    window = _window(qapp, devices)
    try:
        monkeypatch.setattr(
            QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.No)
        )
        window._handle_device_quick_action("reboot_bootloader", SERIAL)
        assert devices.calls == [], "a declined reboot still reached the device"
        assert _jobs(window) == []

        monkeypatch.setattr(
            QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
        )
        window._handle_device_quick_action("reboot_bootloader", SERIAL)
        assert _wait_for(
            qapp, lambda: any(call[2] == "reboot bootloader" for call in devices.calls)
        ), devices.calls
    finally:
        _destroy(window, qapp)
