"""Threading tests — prove the worker scheduler keeps the UI responsive.

These tests verify:
1. Actions targeting different devices run concurrently (overlap in time)
2. Actions targeting the same device serialize (don't overlap)
3. The UI thread is never blocked > 100 ms during execution
4. busyChanged signals fire correctly via check_idle() polling

Run with: QT_QPA_PLATFORM=offscreen python -m pytest tests/test_threading.py -v
"""

from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path
from typing import Any

# Ensure offscreen rendering (no display needed)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# Ensure kokertechdfs is importable
_KOKERTECHDFS = Path(__file__).resolve().parent.parent / "kokertechdfs"
if str(_KOKERTECHDFS.parent) not in sys.path:
    sys.path.insert(0, str(_KOKERTECHDFS.parent))

from PySide6.QtWidgets import QApplication

from kokertechdfs.workers import WorkerScheduler

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_slow_callback(sleep_s: float = 0.5):
    """Return a callback that sleeps for ``sleep_s`` seconds, recording timing."""
    calls: list[tuple[str, float, float]] = []  # (action_id, start, end)
    lock = threading.Lock()

    def callback(action_id: str, params: dict[str, Any]) -> dict[str, Any]:
        t0 = time.monotonic()
        time.sleep(sleep_s)
        t1 = time.monotonic()
        with lock:
            calls.append((action_id, t0, t1))
        return {"ok": True, "message": f"done:{action_id}"}

    callback.calls = calls  # type: ignore[attr-defined]
    callback.lock = lock  # type: ignore[attr-defined]
    return callback


def _make_overlap_callback(sleep_s: float = 0.3):
    """Return a callback that records precise start/end times for overlap detection."""
    events: list[dict[str, Any]] = []
    lock = threading.Lock()

    def callback(action_id: str, params: dict[str, Any]) -> dict[str, Any]:
        t0 = time.monotonic()
        with lock:
            events.append({"action": action_id, "phase": "start", "t": t0})
        time.sleep(sleep_s)
        t1 = time.monotonic()
        with lock:
            events.append({"action": action_id, "phase": "end", "t": t1})
        return {"ok": True}

    callback.events = events  # type: ignore[attr-defined]
    callback.lock = lock  # type: ignore[attr-defined]
    return callback


def _poll_until(scheduler: WorkerScheduler, condition, timeout: float = 3.0):
    """Poll check_idle() and processEvents until condition is met or timeout."""
    app = QApplication.instance()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        scheduler.check_idle()
        if app is not None:
            app.processEvents()
        if condition():
            return True
        time.sleep(0.02)
    return False


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestWorkerSchedulerEnqueue:
    """Basic enqueue and result delivery."""

    def test_enqueue_delivers_result(self) -> None:
        _app = QApplication.instance() or QApplication([])
        cb = _make_slow_callback(sleep_s=0.05)
        scheduler = WorkerScheduler(cb)
        try:
            done = scheduler.enqueue("test.action", {"x": 1})
            assert done.wait(2.0), "Action did not complete within 2 s"
        finally:
            scheduler.shutdown()

    def test_result_has_ok(self) -> None:
        _app = QApplication.instance() or QApplication([])
        cb = _make_slow_callback(sleep_s=0.05)
        scheduler = WorkerScheduler(cb)
        try:
            done = scheduler.enqueue("test.action", {})
            done.wait(2.0)
            # Verify the callback was called and returned ok
            assert len(cb.calls) == 1
            assert cb.calls[0][0] == "test.action"
        finally:
            scheduler.shutdown()


class TestConcurrentDeviceExecution:
    """Actions targeting different devices run concurrently."""

    def test_different_devices_overlap(self) -> None:
        """Two slow actions on different devices should overlap in time."""
        _app = QApplication.instance() or QApplication([])
        cb = _make_overlap_callback(sleep_s=0.4)
        scheduler = WorkerScheduler(cb)
        try:
            done_a = scheduler.enqueue("device.action", {}, target_key="device_A")
            done_b = scheduler.enqueue("device.action", {}, target_key="device_B")

            assert done_a.wait(3.0), "device_A action timed out"
            assert done_b.wait(3.0), "device_B action timed out"

            with cb.lock:
                events = list(cb.events)

            start_times = sorted([e["t"] for e in events if e["phase"] == "start"])
            end_times = sorted([e["t"] for e in events if e["phase"] == "end"])

            assert len(start_times) == 2
            assert len(end_times) == 2
            # Key assertion: second action started before first finished
            assert start_times[1] < end_times[0], (
                f"Actions serialized instead of concurrent: "
                f"start2={start_times[1]:.3f} >= end0={end_times[0]:.3f}"
            )
        finally:
            scheduler.shutdown()


class TestSameDeviceSerialization:
    """Actions targeting the same device serialize (don't overlap)."""

    def test_same_device_no_overlap(self) -> None:
        """Two slow actions on the same device should NOT overlap."""
        _app = QApplication.instance() or QApplication([])
        cb = _make_overlap_callback(sleep_s=0.3)
        scheduler = WorkerScheduler(cb)
        try:
            done_a = scheduler.enqueue("device.action", {}, target_key="device_A")
            done_b = scheduler.enqueue("device.action", {}, target_key="device_A")

            assert done_a.wait(3.0), "First action timed out"
            assert done_b.wait(3.0), "Second action timed out"

            with cb.lock:
                events = list(cb.events)

            start_times = sorted([e["t"] for e in events if e["phase"] == "start"])
            end_times = sorted([e["t"] for e in events if e["phase"] == "end"])

            assert len(start_times) == 2
            assert len(end_times) == 2
            # Key assertion: second action started AFTER first finished
            assert start_times[1] >= end_times[0], (
                f"Actions overlapped instead of serializing: "
                f"start2={start_times[1]:.3f} < end0={end_times[0]:.3f}"
            )
        finally:
            scheduler.shutdown()


class TestNonBlockingUI:
    """The UI thread is never blocked > 100 ms during action execution."""

    def test_ui_thread_not_blocked(self) -> None:
        """Enqueue a slow action and prove the calling thread stays responsive."""
        app = QApplication.instance() or QApplication([])
        cb = _make_slow_callback(sleep_s=0.5)
        scheduler = WorkerScheduler(cb)
        try:
            done = scheduler.enqueue("slow.action", {})

            # Simulate UI work: poll check_idle in a tight loop
            ui_responses: list[float] = []
            while not done.is_set():
                scheduler.check_idle()
                app.processEvents()
                ui_responses.append(time.monotonic())
                time.sleep(0.01)

            # The action took ~500 ms, but the UI thread should have
            # responded multiple times (not blocked for the full duration)
            assert len(ui_responses) > 10, (
                f"UI thread only responded {len(ui_responses)} times "
                f"during a 500 ms action — likely blocked"
            )

            # Each gap between UI responses should be < 100 ms
            for i in range(1, len(ui_responses)):
                gap = ui_responses[i] - ui_responses[i - 1]
                assert gap < 0.1, f"UI thread blocked for {gap:.3f}s at step {i}"
        finally:
            scheduler.shutdown()

    def test_multiple_slow_actions_do_not_block(self) -> None:
        """Two slow actions on different devices don't block the UI."""
        app = QApplication.instance() or QApplication([])
        cb = _make_slow_callback(sleep_s=0.3)
        scheduler = WorkerScheduler(cb)
        try:
            done_a = scheduler.enqueue("a", {}, target_key="dev_a")
            done_b = scheduler.enqueue("b", {}, target_key="dev_b")

            # Simulate UI work
            ui_ticks = 0
            while not (done_a.is_set() and done_b.is_set()):
                scheduler.check_idle()
                app.processEvents()
                ui_ticks += 1
                time.sleep(0.01)

            # UI should have ticked many times across both actions
            assert ui_ticks > 20, f"UI only ticked {ui_ticks} times across two 300 ms actions"
        finally:
            scheduler.shutdown()


class TestBusyChangedSignal:
    """busyChanged fires when work is queued and when lanes go idle."""

    def test_busy_changed_fires(self) -> None:
        _app = QApplication.instance() or QApplication([])
        cb = _make_slow_callback(sleep_s=0.1)
        scheduler = WorkerScheduler(cb)
        busy_states: list[bool] = []
        scheduler.signals.busyChanged.connect(lambda b: busy_states.append(b))
        try:
            done = scheduler.enqueue("test.action", {})
            # busyChanged(True) fires synchronously in enqueue()
            assert True in busy_states, f"busyChanged(True) never fired: {busy_states}"

            done.wait(2.0)
            # Poll check_idle until busyChanged(False) fires
            found = _poll_until(scheduler, lambda: False in busy_states, timeout=2.0)
            assert found, f"busyChanged(False) never fired: {busy_states}"
        finally:
            scheduler.shutdown()

    def test_shared_lane_busy_changed(self) -> None:
        _app = QApplication.instance() or QApplication([])
        cb = _make_slow_callback(sleep_s=0.1)
        scheduler = WorkerScheduler(cb)
        busy_states: list[bool] = []
        scheduler.signals.busyChanged.connect(lambda b: busy_states.append(b))
        try:
            done = scheduler.enqueue("shared.action", {})  # no target_key → shared lane
            assert True in busy_states, f"busyChanged(True) never fired: {busy_states}"

            done.wait(2.0)
            found = _poll_until(scheduler, lambda: False in busy_states, timeout=2.0)
            assert found, f"busyChanged(False) never fired: {busy_states}"
        finally:
            scheduler.shutdown()

    def test_busy_true_only_fires_once_per_lane(self) -> None:
        """busyChanged(True) should fire once when a lane transitions idle→busy."""
        _app = QApplication.instance() or QApplication([])
        cb = _make_slow_callback(sleep_s=0.1)
        scheduler = WorkerScheduler(cb)
        busy_states: list[bool] = []
        scheduler.signals.busyChanged.connect(lambda b: busy_states.append(b))
        try:
            # Two actions on the same lane — only one busyChanged(True)
            done1 = scheduler.enqueue("a", {}, target_key="dev")
            done2 = scheduler.enqueue("b", {}, target_key="dev")
            done1.wait(2.0)
            done2.wait(2.0)
            _poll_until(scheduler, lambda: False in busy_states, timeout=2.0)

            true_count = sum(1 for s in busy_states if s is True)
            false_count = sum(1 for s in busy_states if s is False)
            assert true_count == 1, f"busyChanged(True) fired {true_count} times, expected 1"
            assert false_count == 1, f"busyChanged(False) fired {false_count} times, expected 1"
        finally:
            scheduler.shutdown()


class TestSignalOrdering:
    """Actions complete in submission order within a lane."""

    def test_same_lane_ordering(self) -> None:
        """Three actions on the same device should complete in order."""
        _app = QApplication.instance() or QApplication([])
        call_order: list[str] = []
        lock = threading.Lock()

        def callback(action_id: str, params: dict[str, Any]) -> dict[str, Any]:
            time.sleep(0.05)
            with lock:
                call_order.append(action_id)
            return {"ok": True}

        scheduler = WorkerScheduler(callback)
        try:
            d1 = scheduler.enqueue("first", {}, target_key="dev")
            d2 = scheduler.enqueue("second", {}, target_key="dev")
            d3 = scheduler.enqueue("third", {}, target_key="dev")

            d1.wait(2.0)
            d2.wait(2.0)
            d3.wait(2.0)

            # Callback execution order should match submission order
            assert call_order == ["first", "second", "third"], (
                f"Execution out of order: {call_order}"
            )
        finally:
            scheduler.shutdown()
