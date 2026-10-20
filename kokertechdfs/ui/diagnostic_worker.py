"""Shared diagnostic worker for background ADB checks.

Both :class:`~kokertechdfs.ui.onboarding.OnboardingDialog` and
:class:`~kokertechdfs.ui.adb_setup_dialog.AdbSetupDialog` run ADB
diagnostics in a background thread.  This module extracts the
identical ``_DiagnosticWorker(QThread)`` into a single shared class
so changes to the diagnostic pipeline only need to happen in one place.

Usage::

    from kokertechdfs.ui.diagnostic_worker import (
        DiagnosticWorker,
        stop_diagnostic_worker,
    )

    worker = DiagnosticWorker()
    worker.finished.connect(on_results)
    worker.start()
    ...
    stop_diagnostic_worker(worker)

Lifecycle
---------
A ``QThread`` that is destroyed while its thread is still running makes Qt
abort the whole process (``QThread: Destroyed while thread is still
running``).  A dialog that starts a second pass therefore cannot simply
rebind ``self._worker``: the rebind drops the last reference to the first,
still-running worker, and the abort lands later — typically while some
unrelated widget is being torn down, which is what made the whole-tree GUI
run die in the *next* test file.

:func:`stop_diagnostic_worker` is the one supported way to stop a worker.
It interrupts, joins, and — when the thread refuses to stop inside the
timeout — *retains* the worker until it finishes on its own, so the last
reference is never the one Qt would destroy.
"""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal

# Workers that ignored the join timeout.  Retained until they finish so
# their C++ object cannot be destroyed while the thread is still running.
_ABANDONED: set[DiagnosticWorker] = set()


class DiagnosticWorker(QThread):
    """Run ADB diagnostics in a background thread.

    Emits ``finished(DiagnosticSuite)`` when all checks complete.
    The thread can be interrupted by calling ``requestInterruption()``
    before ``quit()`` — each check calls ``self.isInterruptionRequested``
    between subprocess calls.
    """

    finished = Signal(object)

    def run(self) -> None:
        from kokertechdfs.adb_diagnostics import run_diagnostics

        self.finished.emit(run_diagnostics(interrupted=self.isInterruptionRequested))


def _release(worker: DiagnosticWorker) -> None:
    """Drop the retention taken by :func:`stop_diagnostic_worker`."""
    _ABANDONED.discard(worker)
    worker.deleteLater()


def stop_diagnostic_worker(worker: DiagnosticWorker | None, *, timeout_ms: int = 5000) -> bool:
    """Interrupt and join *worker* without ever destroying a running thread.

    Returns ``True`` when the thread is known to have stopped (or was never
    started), ``False`` when it was still running after *timeout_ms*.  A
    ``False`` result is safe: the worker is retained in module state until it
    finishes, which keeps Qt's destructor from firing mid-run.
    """
    if worker is None or not worker.isRunning():
        return True
    worker.requestInterruption()
    worker.quit()
    if worker.wait(timeout_ms):
        return True
    _ABANDONED.add(worker)
    # `finished` is this class's own Signal(object), so the slot takes the
    # (ignored) suite argument rather than connecting deleteLater directly.
    worker.finished.connect(lambda _suite: _release(worker))
    return False
