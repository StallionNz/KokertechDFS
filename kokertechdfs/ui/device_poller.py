"""Background device polling extracted from DevicePanel.

:class:`DevicePoller` owns the timer, background thread, and provider
query logic.  It emits ``refreshCompleted(list[DeviceRow], str | None)``
on the Qt event-loop thread via an internal QObject bridge, keeping the
panel free of threading concerns.

Usage::

    poller = DevicePoller(provider, refresh_interval_ms=3000)
    poller.refreshCompleted.connect(self._on_refresh_completed)
    poller.start()
    # … later …
    poller.stop()
"""

from __future__ import annotations

import queue
import threading
from typing import Any

from PySide6.QtCore import QObject, QTimer, Signal

from kokertechdfs.ui.device_row import DeviceRow

#: How often the Qt thread checks for a finished provider query.  The worker
#: thread never touches a Qt object: it only puts its result on a plain queue,
#: which this timer drains on the event-loop thread.  Emitting a Qt signal from
#: a raw ``threading.Thread`` is legal but crashed the interpreter under Python
#: 3.12 while the event loop was processing during a pending query.
_DRAIN_INTERVAL_MS = 25


class DevicePoller(QObject):
    """Non-blocking device enumeration with timer-driven refresh.

    Args:
        device_provider: A callable or object with a ``list`` /
            ``list_devices`` / ``list_handles`` method, or ``None``.
        refresh_interval_ms: Milliseconds between automatic refreshes.
    """

    #: (rows, error_message) — emitted on the Qt thread after each refresh.
    refreshCompleted = Signal(object)

    def __init__(
        self,
        device_provider: Any | None = None,
        *,
        refresh_interval_ms: int = 3000,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._provider = device_provider
        self._results: queue.Queue[tuple[list[DeviceRow], str | None]] = queue.Queue()

        self._timer = QTimer(self)
        self._timer.setInterval(refresh_interval_ms)
        self._timer.timeout.connect(self.refresh)

        self._drain_timer = QTimer(self)
        self._drain_timer.setInterval(_DRAIN_INTERVAL_MS)
        self._drain_timer.timeout.connect(self._drain)

        self._in_flight = False
        self._pending = False
        self._stopped = False
        self._thread: threading.Thread | None = None
        self._previous_rows: list[DeviceRow] = []
        self._previous_error: str | None = None

    # -- Lifecycle -----------------------------------------------------------

    def start(self) -> None:
        """Start the refresh timer and trigger an immediate refresh."""
        self._timer.start()
        self._drain_timer.start()
        self.refresh()

    def stop(self, *, timeout_s: float = 2.0) -> None:
        """Stop polling and wait briefly for an active provider query."""
        if self._stopped:
            return
        self._stopped = True
        self._pending = False
        self._timer.stop()
        self._drain_timer.stop()
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=max(0.0, timeout_s))
        while not self._results.empty():
            try:
                self._results.get_nowait()
            except queue.Empty:  # pragma: no cover - raced with the put
                break
        self._in_flight = False

    # -- Manual refresh ------------------------------------------------------

    def refresh(self) -> None:
        """Start a non-blocking provider refresh.

        Device enumeration invokes an external ADB process in the real
        provider, so it must never run on the Qt event-loop thread. A
        second request while one is active is coalesced into one
        follow-up refresh.
        """
        if self._stopped:
            return
        if self._in_flight:
            self._pending = True
            return
        self._in_flight = True
        provider = self._provider
        self._thread = threading.Thread(
            target=self._run_background,
            args=(provider,),
            name="kokertechdfs-device-refresh",
            daemon=True,
        )
        self._thread.start()

    # -- Background work -----------------------------------------------------

    @staticmethod
    def _get_devices(provider: Any | None) -> list[Any]:
        """Query the provider for raw device objects."""
        if provider is None:
            return []
        if callable(provider):
            return list(provider())
        if hasattr(provider, "list_handles"):
            return list(provider.list_handles())
        if hasattr(provider, "list_devices"):
            return list(provider.list_devices())
        if hasattr(provider, "list"):
            return list(provider.list())
        raise TypeError("device provider has no list method")

    @staticmethod
    def _normalize(device: Any) -> DeviceRow:
        """Normalize a raw device dict/object into a DeviceRow."""
        if isinstance(device, dict):
            get = device.get
        else:

            def get(key: str, default: Any = None) -> Any:
                return getattr(device, key, default)

        serial = str(get("serial", ""))
        adb_state = str(get("adb_state", get("state", "unknown")))
        state_value = get("state", adb_state)
        state = getattr(state_value, "value", state_value)
        return DeviceRow(
            serial=serial,
            model=str(get("model", "") or ""),
            adb_state=adb_state,
            state=str(state),
            device=str(get("device", "") or ""),
            transport_id=str(get("transport_id", "") or ""),
        )

    def _run_background(self, provider: Any | None) -> None:
        """Query and normalize devices away from the Qt event loop."""
        try:
            raw_devices = self._get_devices(provider)
            result: tuple[list[DeviceRow], str | None] = (
                [self._normalize(d) for d in raw_devices],
                None,
            )
        except Exception as exc:
            result = ([], f"Unable to query ADB: {exc}")
        self._results.put(result)

    # -- Qt-thread callbacks -------------------------------------------------

    def _drain(self) -> None:
        """Deliver finished provider queries on the Qt event-loop thread."""
        while True:
            try:
                result = self._results.get_nowait()
            except queue.Empty:
                return
            self._on_bridge_completed(result)

    def _on_bridge_completed(self, result: tuple[list[DeviceRow], str | None]) -> None:
        self._in_flight = False
        if self._stopped:
            return
        new_rows, new_error = result
        self._previous_rows = new_rows
        self._previous_error = new_error
        self.refreshCompleted.emit(result)

        pending = self._pending
        self._pending = False
        if pending and not self._stopped:
            self.refresh()

    # -- Properties ----------------------------------------------------------

    @property
    def in_flight(self) -> bool:
        """Whether a provider query is currently running."""
        return self._in_flight

    @property
    def timer(self) -> QTimer:
        return self._timer

    @property
    def previous_rows(self) -> list[DeviceRow]:
        return list(self._previous_rows)

    @property
    def previous_error(self) -> str | None:
        return self._previous_error
