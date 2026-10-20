"""Regression tests for GUI shutdown cleanup."""

from __future__ import annotations

import time

import pytest

pytestmark = pytest.mark.gui


class SlowProvider:
    def __init__(self, delay: float = 0.15):
        self.delay = delay
        self.calls = 0

    def list_devices(self):
        self.calls += 1
        time.sleep(self.delay)
        return [
            {
                "serial": "late-device",
                "adb_state": "device",
                "state": "authorized",
            }
        ]


def _process_until(qapp, condition, timeout: float = 1.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        qapp.processEvents()
        if condition():
            return True
        time.sleep(0.01)
    qapp.processEvents()
    return condition()


def test_device_panel_ignores_late_refresh_after_stop(qapp):
    from kokertechdfs.ui.device_panel import DevicePanel

    panel = DevicePanel(SlowProvider())
    try:
        assert panel.refresh_in_flight is True
        panel.stop()
        assert not panel.refresh_timer.isActive()
        assert panel.scan_status.text() == "Stopped"
        assert _process_until(qapp, lambda: not panel.refresh_in_flight, timeout=1.0)
        assert panel.device_list.count() == 0
    finally:
        panel.close()


def test_main_window_shutdown_stops_device_panel_and_popups(qapp):
    from kokertechdfs.ui.main_window import MainWindow

    catalog = {
        "modules": [
            {
                "id": "evidence",
                "label": "Evidence",
                "actions": [
                    {
                        "id": "evidence.inspect",
                        "label": "Inspect",
                        "fields": [],
                        "requires_device": False,
                        "confirm": False,
                        "hidden": False,
                    }
                ],
            }
        ]
    }
    window = MainWindow(catalog=catalog, callback=lambda *_: {"ok": True})
    try:
        window._on_module_clicked("evidence")
        assert len(window.module_windows) == 1
        window.shutdown()
        window.shutdown()
        assert not window.get_device_panel().refresh_timer.isActive()
        assert window.module_windows == ()
    finally:
        window.close()


def test_worker_scheduler_shutdown_is_idempotent_and_rejects_new_work(qapp):
    from kokertechdfs.workers import WorkerScheduler

    scheduler = WorkerScheduler(lambda *_: {"ok": True})
    scheduler.shutdown()
    scheduler.shutdown()
    with pytest.raises(RuntimeError, match="shut down"):
        scheduler.enqueue("after.shutdown", {})
