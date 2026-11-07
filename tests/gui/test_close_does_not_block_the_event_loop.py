"""Closing a window must show the work it waits for, and keep running.

``ModuleWindow.closeEvent`` only called ``scheduler.shutdown()``.  A lane stops
between actions, so an in-flight device call held the GUI thread for the 2 s
grace plus the 8 s escalation — per window, serially — with no state on screen
and no way to drop the actions queued behind the running one.  Quit and the
case/project switch took the same path, so the whole application froze.

The tests here hold the lane in a slow action, close the window, and watch from
a ``QTimer``: a timer only fires while the event loop runs, so the tick count is
the measure of "the loop stayed live", and the banner is the measure of "the
examiner can see what is happening".
"""

from __future__ import annotations

import threading
import time

import pytest
from PySide6.QtCore import QTimer

from kokertechdfs.ui.module_window import ModuleWindow

pytestmark = pytest.mark.gui

SERIAL = "serial-close"


class _Recorder:
    """Engine stand-in: records the calls and can hold one open."""

    def __init__(self, delay: float = 0.0) -> None:
        self.delay = delay
        self.started = threading.Event()
        self.calls: list[str] = []
        self._lock = threading.Lock()

    def __call__(self, action_id: str, params: dict) -> dict:
        with self._lock:
            self.calls.append(action_id)
        self.started.set()
        if self.delay:
            time.sleep(self.delay)
        return {"ok": True}


def _module() -> dict:
    return {"id": "evidence", "label": "Evidence", "actions": []}


def test_closing_a_busy_window_shows_the_action_and_keeps_ticking(qapp, tracked):
    recorder = _Recorder(0.6)
    window = tracked(ModuleWindow(_module(), recorder, device_serial=SERIAL))
    window._scheduler.enqueue("device.shell", {}, target_key=SERIAL)
    assert recorder.started.wait(2.0), "the lane never started the action"

    ticks: list[float] = []
    banners: list[str] = []
    ticker = QTimer()
    ticker.setInterval(10)
    ticker.timeout.connect(lambda: ticks.append(time.monotonic()))
    ticker.start()
    probe = QTimer()
    probe.setInterval(20)
    probe.timeout.connect(lambda: banners.append(window.result_view.banner.text()))
    probe.start()

    started_at = time.monotonic()
    window.close()
    elapsed = time.monotonic() - started_at
    ticker.stop()
    probe.stop()

    assert elapsed < 5.0, f"close blocked for {elapsed:.1f}s on a 0.6s action"
    assert len(ticks) >= 5, (
        f"the event loop stopped while closing ({len(ticks)} ticks in {elapsed:.2f}s): "
        "a timer can only fire if the close path pumps the loop"
    )
    assert any("Finishing device.shell" in text for text in banners), banners
    assert any(SERIAL in text for text in banners), banners


def test_cancel_drops_the_queued_actions_but_waits_for_the_running_one(qapp, tracked):
    recorder = _Recorder(0.6)
    window = tracked(ModuleWindow(_module(), recorder, device_serial=SERIAL))
    window._scheduler.enqueue("device.shell", {}, target_key=SERIAL)
    assert recorder.started.wait(2.0), "the lane never started the action"
    window._scheduler.enqueue("device.reboot", {}, target_key=SERIAL)

    banners: list[str] = []
    probe = QTimer()
    probe.setInterval(20)
    probe.timeout.connect(lambda: banners.append(window.result_view.banner.text()))
    probe.start()
    # Fires from inside the close path: only a pumped loop runs it.
    QTimer.singleShot(50, window.cancel_finishing)

    window.close()
    probe.stop()

    assert recorder.calls == ["device.shell"], recorder.calls
    assert any("Cancel" in text or "cancel" in text for text in banners), banners


class _AcceptedBundleDialog:
    """Stand-in for the modal bundle dialog: no one is here to click Export."""

    class DialogCode:
        Accepted = 1

    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs

    def exec(self) -> int:
        return self.DialogCode.Accepted

    def selection(self) -> dict:
        return {}


def _pump_until(qapp, condition, timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        qapp.processEvents()
        if condition():
            return True
        time.sleep(0.005)
    qapp.processEvents()
    return condition()


def test_closing_while_a_bundle_export_runs_keeps_the_loop_alive(
    qapp, tracked, monkeypatch: pytest.MonkeyPatch, tmp_path
):
    """The export join was the one unpumped wait left in the close path.

    ``closeEvent`` cancelled the export and then joined it with a bare
    ``worker.wait(5000)``.  Cancel is cooperative between artifacts, so one
    large artifact held the GUI thread for the whole timeout with nothing on
    screen — beside a lane wait that pumps in 25 ms slices for exactly this
    reason (scan F-21).  A timer only fires while the loop runs, so the tick
    count measured from inside ``close()`` is the measure of the fix.
    """
    import kokertechdfs.exports as exports_mod

    def slow_export(case_dir, *, progress=None, cancelled=None, **kwargs):
        if progress is not None:
            progress(0, 1)
        time.sleep(1.2)
        return {"output": "bundle.zip", "bundle_path": "bundle.zip"}

    monkeypatch.setattr(exports_mod, "export_case_bundle", slow_export)
    monkeypatch.setattr(
        "kokertechdfs.ui.export_dialog.BundleExportDialog", _AcceptedBundleDialog
    )

    window = tracked(ModuleWindow(_module(), lambda action_id, params: {"ok": True}))
    window.set_case_context("CASE-EXPORT", str(tmp_path))
    monkeypatch.setattr(
        window._export_orch, "_discover_bundle_filters", lambda: ([], [], [], None)
    )
    window._export_orch.bundle_export()
    assert _pump_until(qapp, window._export_orch.export_in_progress), (
        "the bundle export never started"
    )

    ticks: list[float] = []
    ticker = QTimer()
    ticker.setInterval(10)
    ticker.timeout.connect(lambda: ticks.append(time.monotonic()))
    ticker.start()

    started_at = time.monotonic()
    window.close()
    elapsed = time.monotonic() - started_at
    ticker.stop()

    assert elapsed < 5.0, f"close blocked for {elapsed:.1f}s on a 1.2s export"
    assert len(ticks) >= 5, (
        f"the event loop stopped while joining the export ({len(ticks)} ticks in "
        f"{elapsed:.2f}s): a timer can only fire if the join pumps the loop"
    )
    assert window.isHidden(), "the window stayed open after the export joined"


def test_quitting_keeps_the_loop_alive_while_a_popup_finishes(qapp, tracked):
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
    recorder = _Recorder(0.6)
    window = tracked(MainWindow(catalog=catalog, callback=recorder))
    window._on_module_clicked("evidence")
    assert len(window.module_windows) == 1, "the popup did not open"
    popup = window.module_windows[0]
    popup._scheduler.enqueue("device.shell", {}, target_key=SERIAL)
    assert recorder.started.wait(2.0), "the lane never started the action"

    ticks: list[float] = []
    ticker = QTimer()
    ticker.setInterval(10)
    ticker.timeout.connect(lambda: ticks.append(time.monotonic()))
    ticker.start()

    window.shutdown()
    ticker.stop()

    assert len(ticks) >= 5, (
        f"quit stopped the event loop while a popup finished ({len(ticks)} ticks)"
    )
    assert window.module_windows == (), "the popup survived the quit"
