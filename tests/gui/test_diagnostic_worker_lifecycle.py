"""Regression tests for the diagnostic worker's thread lifecycle.

A ``QThread`` destroyed while its thread is still running makes Qt abort the
process.  ``AdbSetupDialog`` re-runs diagnostics from four paths (button,
connect, restart, pair), so a pass can still be in flight when the next one
starts; rebinding ``self._diag_worker`` used to drop the last reference to the
running worker and kill the interpreter, which is what made a single-process
run of ``tests/gui`` die in the next test file.
"""

from __future__ import annotations

import threading
import time

import pytest
from PySide6.QtCore import QThread, Signal

from kokertechdfs.ui import diagnostic_worker
from kokertechdfs.ui.adb_setup_dialog import AdbSetupDialog
from kokertechdfs.ui.diagnostic_worker import stop_diagnostic_worker

pytestmark = [pytest.mark.gui]


class _GatedWorker(QThread):
    """A worker that ignores interruption and stops only when its gate opens."""

    finished = Signal(object)

    def __init__(self, gate: threading.Event, started: threading.Event) -> None:
        super().__init__()
        self._gate = gate
        self._started = started

    def run(self) -> None:
        self._started.set()
        self._gate.wait(30)
        self.finished.emit(None)


def _pump_until(qapp, condition, *, attempts: int = 200) -> bool:
    """Process events until *condition* holds (release runs on the event loop)."""
    for _ in range(attempts):
        qapp.processEvents()
        if condition():
            return True
        time.sleep(0.01)
    return condition()


def test_stop_is_a_noop_for_a_missing_or_unstarted_worker(qapp) -> None:
    assert stop_diagnostic_worker(None) is True
    assert stop_diagnostic_worker(_GatedWorker(threading.Event(), threading.Event())) is True


def test_stop_joins_a_worker_that_cooperates(qapp) -> None:
    gate = threading.Event()
    started = threading.Event()
    gate.set()
    worker = _GatedWorker(gate, started)
    worker.start()
    assert started.wait(5), "worker never started"

    assert stop_diagnostic_worker(worker, timeout_ms=5000) is True
    assert not worker.isRunning()


def test_unstoppable_worker_is_retained_until_it_finishes(qapp) -> None:
    gate = threading.Event()
    started = threading.Event()
    worker = _GatedWorker(gate, started)
    worker.start()
    assert started.wait(5), "worker never started"

    assert stop_diagnostic_worker(worker, timeout_ms=50) is False
    assert worker in diagnostic_worker._ABANDONED, (
        "a worker that ignored the join timeout must be retained, or Qt will "
        "destroy it while running"
    )
    assert worker.isRunning()

    gate.set()
    assert worker.wait(5000)
    assert _pump_until(qapp, lambda: worker not in diagnostic_worker._ABANDONED), (
        "retention must be released once the thread actually finishes"
    )


def test_rerun_keeps_the_superseded_worker_alive(qapp, monkeypatch) -> None:
    gate = threading.Event()
    started = threading.Event()
    monkeypatch.setattr(
        "kokertechdfs.ui.adb_setup_dialog.DiagnosticWorker",
        lambda: _GatedWorker(gate, started),
    )
    dlg = AdbSetupDialog()
    try:
        dlg._run_diagnostics()
        assert started.wait(5), "the first diagnostic pass never started"
        first = dlg._diag_worker

        # The second pass cannot join the first (it ignores interruption), so
        # it must retain it instead of dropping the last reference.
        dlg._run_diagnostics()

        assert dlg._diag_worker is not first, "a second pass should replace the worker"
        assert first in diagnostic_worker._ABANDONED
        assert first.isRunning()
    finally:
        gate.set()
        stop_diagnostic_worker(dlg._diag_worker)
        dlg.close()
