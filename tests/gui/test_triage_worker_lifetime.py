"""A triage stage that outlives the five-second wait must not take the process.

``TriageWizardDialog._stop_worker`` called ``worker.wait(5000)`` and discarded
the result.  The worker is parented to the dialog and the caller holds only a
local reference, so a stage still running after five seconds was destroyed with
its ``QThread`` alive — the interpreter abort that ``workers.py`` was written to
prevent for module lanes.
"""

from __future__ import annotations

import threading
import time

import pytest

import kokertechdfs.ui.triage_wizard as triage_wizard

pytestmark = pytest.mark.gui


def test_a_stage_that_outlives_the_wait_is_retained_not_destroyed(
    qapp, tracked, monkeypatch: pytest.MonkeyPatch
):
    # The real wait is five seconds; the behaviour under test is what happens
    # when it expires, not how long it is.
    monkeypatch.setattr(triage_wizard, "_WORKER_WAIT_MS", 100)
    started = threading.Event()

    def callback(action_id: str, params: dict) -> dict:
        started.set()
        time.sleep(0.5)
        return {"ok": True}

    wizard = tracked(triage_wizard.TriageWizardDialog(callback, "serial-triage"))
    for stage_id, box in wizard._stage_checkboxes.items():
        box.setChecked(stage_id == "device_profile")
    wizard._start_triage()
    assert started.wait(2.0), "the stage never started"
    worker = wizard._worker
    assert worker is not None

    wizard.reject()

    assert worker in triage_wizard.retained_triage_workers(), (
        "a stage that outlived the wait was dropped with its dialog; "
        "destroying a running QThread aborts the interpreter"
    )
    log = wizard._log_terminal.toPlainText()
    assert "still running" in log, log
    assert "device_profile" in log or "Device & Build Profile" in log, log

    # Let the retained stage finish so the test leaves no thread behind.
    assert worker.wait(5000), "the retained stage never finished"
