"""Two runs of one action, and quick actions that must not freeze the window.

Both defects are in ``MainWindow``: ``_active_job_map`` was keyed by action id, so
a second run of the same action overwrote the first run's job id and the first
result marked the second row; and the device-panel quick-action slot called the
engine callback on the event-loop thread.
"""

from __future__ import annotations

import threading
import time

import pytest
from PySide6.QtCore import QTimer
from shiboken6 import delete

from kokertechdfs.ui.main_window import MainWindow

pytestmark = pytest.mark.gui


def _window(qapp, callback=None) -> MainWindow:
    return MainWindow(catalog={"modules": []}, callback=callback or (lambda *_: {"ok": True}))


def _destroy(window: MainWindow, qapp) -> None:
    """Tear the window down now, not whenever the collector gets to it.

    These windows own worker lanes and timers. Leaving the C++ half of the
    window to be deleted by a garbage collection that lands inside another
    test's ``processEvents`` crashed the rest of the suite with an access
    violation, so the teardown is deterministic here.
    """
    window.shutdown()
    window.close()
    window.deleteLater()
    qapp.processEvents()
    delete(window)


def test_two_runs_of_one_action_get_their_own_job_rows(qapp) -> None:
    window = _window(qapp)
    try:
        window._on_job_started("device.info", window_key="window-1")
        window._on_job_started("device.info", window_key="window-2")

        jobs = window._job_monitor_dock.monitor._jobs
        assert len(jobs) == 2
        first, second = jobs.values()
        assert first.job_id != second.job_id

        window._on_job_finished("device.info", {"ok": True}, window_key="window-1")

        assert first.status == "completed"
        # The other run is still in flight, not marked complete by the first
        # result and not stranded without a row.
        assert second.status == "running"
    finally:
        _destroy(window, qapp)


def test_a_device_quick_action_does_not_block_the_event_loop(qapp) -> None:
    gate = threading.Event()

    def callback(action_id: str, _params: dict) -> dict:
        gate.wait(5)
        return {"ok": True}

    window = _window(qapp, callback)
    ticks: list[int] = []
    ticker = QTimer()
    ticker.setInterval(10)
    ticker.timeout.connect(lambda: ticks.append(1))
    ticker.start()
    try:
        started = time.monotonic()
        window._handle_device_quick_action("logcat", "SERIAL-1")
        # The slot returns without waiting for ADB; the old version blocked here
        # until the callback returned, which the gate held for its full timeout.
        assert time.monotonic() - started < 1.0
        assert window._device_panel._quick_actions_widget.isEnabled() is False

        deadline = time.monotonic() + 2
        while time.monotonic() < deadline and not ticks:
            qapp.processEvents()
            time.sleep(0.01)
        assert ticks, "the event loop did not run while the quick action was pending"

        gate.set()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            qapp.processEvents()
            if window._device_panel._quick_actions_widget.isEnabled():
                break
            time.sleep(0.01)
        assert window._device_panel._quick_actions_widget.isEnabled() is True
    finally:
        gate.set()
        ticker.stop()
        _destroy(window, qapp)
