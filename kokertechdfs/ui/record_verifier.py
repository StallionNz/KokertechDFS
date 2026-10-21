"""Verify a case's authorisation trail off the UI thread.

``read_auth_records`` streams and re-hashes the whole trail. Called from
``MainWindow._apply_active_case`` it ran on the event-loop thread, so switching
into a case froze the interface: measured 106.0 ms for a 5,000-record trail on
this machine, growing linearly with the trail (track 2,
``the_record_verdict_must_reach_every_surface_20261021``, recorded limitation).

The worker thread touches no Qt object. It puts its answer on a plain queue and
a timer drains that queue on the event-loop thread — the shape
:class:`~kokertechdfs.ui.device_poller.DevicePoller` already uses, because
emitting a Qt signal from a raw thread crashed the interpreter under Python 3.12
while the loop was processing a pending query.

Every request carries a generation, so an answer about the case the operator
just left is dropped instead of painting over the one they are looking at.

Usage::

    from kokertechdfs.ui.record_verifier import RecordVerifier

    verifier = RecordVerifier(parent=self)
    verifier.verified.connect(self._on_record_verified)
    verifier.verify(case_dir)
    ...  # later
    verifier.stop()
"""

from __future__ import annotations

import queue
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QTimer, Signal

#: How often the event-loop thread collects a finished read.
_DRAIN_INTERVAL_MS = 25


def _read_case_record(case_dir: Path) -> Any:
    """Return the ``AuthLogRead`` for *case_dir* (the whole read, on this thread)."""
    from kokertechdfs.auth_log import read_auth_records

    return read_auth_records(case_dir=case_dir)


class RecordVerifier(QObject):
    """Read one case's auth log on a worker thread, deliver on the UI thread.

    ``verified`` carries ``(case_dir, status, broken_at)`` — the same three
    values the status bar needs, so the slot that receives it does no reading.
    A read that raises is reported as ``unknown`` rather than as a verdict.
    """

    verified = Signal(str, object, object)

    def __init__(
        self,
        *,
        reader: Callable[[Path], Any] | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._reader = reader or _read_case_record
        self._results: queue.Queue[tuple[int, str, str, int | None]] = queue.Queue()
        self._threads: set[threading.Thread] = set()
        self._generation = 0

        self._drain = QTimer(self)
        self._drain.setInterval(_DRAIN_INTERVAL_MS)
        self._drain.timeout.connect(self._deliver)
        self._drain.start()

    def verify(self, case_dir: str | Path) -> None:
        """Start verifying *case_dir*; answers to earlier requests are discarded."""
        self._generation += 1
        thread = threading.Thread(
            target=self._run,
            args=(self._generation, Path(case_dir)),
            name="dfs-record-verify",
            daemon=True,
        )
        self._threads.add(thread)
        thread.start()

    def stop(self, *, timeout_s: float = 2.0) -> None:
        """Stop delivering and join any read still in flight."""
        self._drain.stop()
        self._generation += 1
        for thread in list(self._threads):
            if thread.is_alive():
                thread.join(timeout_s)

    # -- worker --------------------------------------------------------------

    def _run(self, generation: int, case_dir: Path) -> None:
        try:
            read = self._reader(case_dir)
            status = str(getattr(read, "status", "unknown") or "unknown")
            broken_at = getattr(read, "broken_at", None)
        except Exception:
            # A read that failed is not a verdict: the same mapping the
            # synchronous version used, kept so the label cannot claim a state
            # the reader never returned.
            status, broken_at = "unknown", None
        finally:
            self._threads.discard(threading.current_thread())
        self._results.put((generation, str(case_dir), status, broken_at))

    def _deliver(self) -> None:
        while True:
            try:
                generation, case_dir, status, broken_at = self._results.get_nowait()
            except queue.Empty:
                return
            if generation != self._generation:
                # The operator moved on; this answer is about a previous case.
                continue
            self.verified.emit(case_dir, status, broken_at)
