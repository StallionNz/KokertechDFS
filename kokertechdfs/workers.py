"""Async execution layer for the KokertechDFS GUI.

Provides :class:`WorkerScheduler` — a per-device action scheduler that
keeps the UI responsive by running actions on background threads and
marshalling results back via Qt signals.

Design (PRD §5, Architecture §5):

- Actions targeting **different devices** may run concurrently.
- Actions targeting the **same device** are serialized in submission order.
- A **shared lane** handles device-independent actions conservatively.
- Results are emitted via Qt signals — never via direct widget access.

Key classes:

- :class:`WorkerScheduler` — the top-level scheduler.  Routes actions
to device-specific lanes or the shared lane.  Must call
:meth:`check_idle` periodically (e.g. via QTimer at 100 ms) to emit
``busyChanged(False)`` on the main thread when all lanes drain.

- :class:`WorkerLane` — a single-threaded ``QThread`` that processes
actions for one target key (device serial or ``__shared__``).  Actions
are pulled from an internal queue and executed one at a time.

- :class:`WorkerSignals` — Qt signals: ``resultReady(action_id, result)``
and ``busyChanged(busy)``.

- :class:`ResultBridge` — thread-safe queue that bridges worker-thread
results to the main thread.  Worker threads call :meth:`post`;
the main thread calls :meth:`drain` to emit signals.

Lifecycle in a ModuleWindow::

    1. ModuleWindow creates WorkerScheduler(callback)
    2. A QTimer polls scheduler.check_idle() every 25 ms
    3. run_selected() calls scheduler.enqueue(action_id, params, device_serial)
    4. The scheduler creates/reuses a WorkerLane for the device key
    5. The lane's QThread executes the callback
    6. Result arrives via ResultBridge → resultReady signal
    7. ModuleWindow._on_result() displays the result
    8. On close, ModuleWindow calls scheduler.shutdown()

Usage::

    from PySide6.QtCore import QObject
    from kokertechdfs.workers import WorkerScheduler

    class MyWindow(QObject):
        def __init__(self):
            super().__init__()
            self.scheduler = WorkerScheduler(callback)
            self.scheduler.signals.resultReady.connect(self.on_result)
            self.scheduler.signals.busyChanged.connect(self.on_busy)

        def run_action(self, action_id, params, device_serial=None):
            self.scheduler.enqueue(action_id, params, target_key=device_serial)
"""

from __future__ import annotations

import logging
import queue
import threading
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QThread, Signal

_log = logging.getLogger(__name__)

#: How long :meth:`WorkerScheduler.shutdown` waits for a lane to finish its
#: current action, and how long the single escalated retry runs.  A lane only
#: stops between actions, so a device call can outlast both — and destroying a
#: running ``QThread`` aborts the interpreter, the failure this project has
#: already paid for twice (``DiagnosticWorker`` and the adb-setup dialog).
_SHUTDOWN_GRACE_MS = 2000
_SHUTDOWN_ESCALATED_WAIT_MS = 8000

# ---------------------------------------------------------------------------
# Signals — the only UI-thread communication channel
# ---------------------------------------------------------------------------


class WorkerSignals(QObject):
    """Qt signals emitted by the scheduler to marshal results to the UI."""

    #: Emitted when an action completes.  Args: (action_id, result_dict)
    resultReady = Signal(str, dict)

    #: Emitted when the scheduler transitions between idle and busy.
    #: Args: (busy: bool)
    busyChanged = Signal(bool)


# ---------------------------------------------------------------------------
# Worker lane — processes actions for one target sequentially
# ---------------------------------------------------------------------------


class WorkerLane(QThread):
    """A single-threaded worker that processes actions for one target key.

    Actions are pulled from an internal queue and executed one at a time.
    The target key is either a device serial or the shared-lane sentinel.
    """

    #: Sentinel for the shared (device-independent) lane
    SHARED = "__shared__"

    def __init__(
        self,
        target_key: str,
        callback: Callable[[str, dict[str, Any]], dict[str, Any]],
        on_result: Callable[[str, dict], None],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.target_key = target_key
        self._callback = callback
        self._on_result = on_result
        self._queue: queue.Queue[tuple[str, dict[str, Any], threading.Event]] = queue.Queue()
        self._stop = threading.Event()
        # True when there is queued or executing work.
        self._has_work = threading.Event()

    def enqueue(self, action_id: str, params: dict[str, Any]) -> threading.Event:
        """Add an action to this lane's queue.

        Returns a :class:`threading.Event` that is set when the action
        completes (useful for tests that need to wait for completion).
        """
        done = threading.Event()
        self._queue.put((action_id, params, done))
        self._has_work.set()
        return done

    def stop(self) -> None:
        """Stop after the current action and cancel queued actions."""
        self._stop.set()
        while True:
            try:
                _action_id, _params, done_event = self._queue.get_nowait()
            except queue.Empty:
                break
            done_event.set()

    @property
    def is_idle(self) -> bool:
        """True if the lane has no queued or executing action."""
        return not self._has_work.is_set()

    def run(self) -> None:  # noqa: C901 — deliberate tight loop
        """Thread main loop — pull and execute actions until stopped."""
        while not self._stop.is_set():
            try:
                action_id, params, done_event = self._queue.get(timeout=0.1)
            except queue.Empty:
                continue

            try:
                result = self._callback(action_id, params)
            except Exception as exc:
                result = {"ok": False, "error": str(exc)}

            self._on_result(action_id, result)
            done_event.set()

            # Clear has_work if queue is now empty (lane is idle)
            if self._queue.empty():
                self._has_work.clear()


# ---------------------------------------------------------------------------
# Worker scheduler — routes actions to the right lane
# ---------------------------------------------------------------------------

_SHARED_KEY = WorkerLane.SHARED


class WorkerScheduler:
    """Per-device action scheduler with Qt signal marshalling.

    Routes actions to device-specific lanes (concurrent across devices,
    serialized within each device) or the shared lane (conservative).

    Idle detection: :meth:`check_idle` must be called periodically from
    the main thread (e.g. via a ``QTimer`` at 100 ms) so that
    ``busyChanged(False)`` is emitted on the main thread when all lanes
    drain.
    """

    def __init__(
        self,
        callback: Callable[[str, dict[str, Any]], dict[str, Any]],
        parent: QObject | None = None,
    ) -> None:
        self._callback = callback
        self.signals = WorkerSignals(parent)
        self.result_bridge = ResultBridge(parent)
        self.result_bridge.resultReady.connect(self.signals.resultReady.emit)
        self._lanes: dict[str, WorkerLane] = {}
        self._lock = threading.Lock()
        # Track which lanes are currently busy (have queued or running work)
        self._busy_lanes: set[str] = set()
        self._shutdown_started = False
        # Lanes still executing an action when shutdown gave up waiting.  They
        # are held here so nothing can collect a running QThread.
        self._retained_lanes: list[WorkerLane] = []

    def enqueue(
        self,
        action_id: str,
        params: dict[str, Any],
        target_key: str | None = None,
    ) -> threading.Event:
        """Enqueue an action for execution.

        Args:
            action_id: The action to run (e.g. ``"core.health"``).
            params: Action parameters.
            target_key: Device serial for device-targeted actions, or
                ``None`` for device-independent actions (routed to the
                shared lane).

        Returns:
            A :class:`threading.Event` set when the action completes.
        """
        if self._shutdown_started:
            raise RuntimeError("WorkerScheduler is shut down")
        key = target_key or _SHARED_KEY

        # Snapshot idle state BEFORE creating/starting the lane, because
        # _get_or_create_lane starts the QThread which makes is_idle
        # return False immediately.
        with self._lock:
            lane_exists = key in self._lanes
            was_idle = (not lane_exists) or self._lanes[key].is_idle

        lane = self._get_or_create_lane(key)
        done_event = lane.enqueue(action_id, params)

        with self._lock:
            self._busy_lanes.add(key)

        if was_idle:
            self.signals.busyChanged.emit(True)

        return done_event

    def check_idle(self) -> None:
        """Poll for idle lanes and emit ``busyChanged(False)`` when drained.

        Call this from the main thread on a QTimer (e.g. every 100 ms).
        """
        # Deliver completed results from the main thread before checking
        # idle state so popup widgets see the final result promptly.
        self.result_bridge.drain()

        with self._lock:
            still_busy: set[str] = set()
            for key in list(self._busy_lanes):
                lane = self._lanes.get(key)
                if lane is not None and not lane.is_idle:
                    still_busy.add(key)
            became_idle = self._busy_lanes - still_busy
            self._busy_lanes = still_busy

        for _key in became_idle:
            self.signals.busyChanged.emit(False)

    @property
    def retained_lanes(self) -> tuple[WorkerLane, ...]:
        """Lanes that outlived shutdown and are deliberately kept alive."""
        return tuple(self._retained_lanes)

    def shutdown(self) -> None:
        """Stop all lanes gracefully and prevent future work.

        ``WorkerLane.stop()`` finishes the action that is already running, so a
        slow device call can outlast the wait.  If it does, the lane is
        retained rather than dropped: Qt aborts the whole interpreter when a
        running ``QThread`` is destroyed, and this repository has already paid
        for that failure twice.
        """
        with self._lock:
            if self._shutdown_started:
                return
            self._shutdown_started = True
            lanes = tuple(self._lanes.values())
            self._busy_lanes.clear()
        for lane in lanes:
            lane.stop()
        for lane in lanes:
            if lane.wait(_SHUTDOWN_GRACE_MS):
                continue
            if lane.wait(_SHUTDOWN_ESCALATED_WAIT_MS):
                continue
            self._retained_lanes.append(lane)
            _log.warning(
                "worker lane %s is still running after shutdown; retaining the thread",
                lane.target_key,
            )

    def _get_or_create_lane(self, key: str) -> WorkerLane:
        with self._lock:
            if key not in self._lanes:
                lane = WorkerLane(key, self._callback, self._handle_result)
                self._lanes[key] = lane
                lane.start()
            return self._lanes[key]

    def _handle_result(self, action_id: str, result: dict) -> None:
        """Called from worker threads when an action completes.

        This is a thread-safe callback — it only updates internal state.
        The actual ``resultReady`` and ``busyChanged`` signals are emitted
        on the main thread via :meth:`check_idle` and the result delivery
        path.
        """
        # Worker threads only enqueue here.  The owning GUI timer calls
        # ResultBridge.drain() on the main thread, which emits the Qt signal
        # safely without touching widgets from a worker.
        self.result_bridge.post(action_id, result)


# ---------------------------------------------------------------------------
# Result delivery helper — for connecting worker results to the main thread
# ---------------------------------------------------------------------------


class ResultBridge(QObject):
    """Bridges worker-thread results to the main thread via a queue.

    Worker threads call :meth:`post` (thread-safe).  The main thread
    calls :meth:`drain` (e.g. on a QTimer) to emit ``resultReady`` on
    the main thread.
    """

    resultReady = Signal(str, dict)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._queue: queue.Queue[tuple[str, dict]] = queue.Queue()

    def post(self, action_id: str, result: dict) -> None:
        """Thread-safe: enqueue a result for main-thread delivery."""
        self._queue.put((action_id, result))

    def drain(self) -> None:
        """Main-thread: emit all queued results as signals."""
        while not self._queue.empty():
            try:
                action_id, result = self._queue.get_nowait()
            except queue.Empty:
                break
            self.resultReady.emit(action_id, result)
