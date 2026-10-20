"""``WorkerScheduler.shutdown`` must never hand a running thread to Qt.

A lane stops only between actions, so an in-flight device call can outlast the
shutdown wait.  Dropping the last reference then makes Qt abort the whole
interpreter ("QThread: Destroyed while thread is still running"), which this
project has already paid for twice (``DiagnosticWorker`` and the adb-setup
dialog).  ``shutdown()`` therefore escalates once and, if the lane is still
busy, retains it permanently.
"""

from __future__ import annotations

import threading
import time

import pytest

pytestmark = pytest.mark.gui


def _slow_callback(delay: float, running: threading.Event):
    def callback(action_id: str, params: dict) -> dict:
        running.set()
        time.sleep(delay)
        return {"ok": True}

    return callback


def test_busy_lane_is_retained_instead_of_destroyed(qapp, monkeypatch):
    import kokertechdfs.workers as workers_mod

    monkeypatch.setattr(workers_mod, "_SHUTDOWN_GRACE_MS", 20)
    monkeypatch.setattr(workers_mod, "_SHUTDOWN_ESCALATED_WAIT_MS", 20)

    running = threading.Event()
    callback = _slow_callback(0.4, running)
    scheduler = workers_mod.WorkerScheduler(callback, parent=None)
    scheduler.enqueue("device.list", {}, target_key="serial-1")

    assert running.wait(2.0), "the lane never started the action"
    scheduler.shutdown()

    retained = scheduler.retained_lanes
    assert len(retained) == 1
    assert retained[0].target_key == "serial-1"

    # Let the action finish and the lane exit so the test leaves nothing behind.
    assert retained[0].wait(5000), "retained lane did not stop after its action"


def test_idle_lane_is_not_retained(qapp, monkeypatch):
    import kokertechdfs.workers as workers_mod

    monkeypatch.setattr(workers_mod, "_SHUTDOWN_GRACE_MS", 2000)
    monkeypatch.setattr(workers_mod, "_SHUTDOWN_ESCALATED_WAIT_MS", 2000)

    running = threading.Event()
    scheduler = workers_mod.WorkerScheduler(_slow_callback(0.0, running), parent=None)
    done = scheduler.enqueue("device.list", {}, target_key="serial-2")
    assert done.wait(2.0)

    scheduler.shutdown()
    assert scheduler.retained_lanes == ()
