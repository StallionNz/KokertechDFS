"""A bundle export must not run in the button's slot.

``ExportOrchestrator.bundle_export`` called ``export_case_bundle`` directly, on
the GUI thread: it hashes every registered artifact and deflates the ZIP with
the event loop stopped.  These tests drive the orchestrator with a stand-in that
records which thread it ran on and reports progress, so they check the dispatch
rather than the engine (``tests/unit/test_bundle_export_partial.py`` covers the
engine and the partial-file contract).
"""

from __future__ import annotations

import threading
import time

import pytest
from PySide6.QtCore import QTimer

import kokertechdfs.exports as exports_mod
from kokertechdfs.ui.export_orchestrator import ExportOrchestrator
from kokertechdfs.ui.result_view import ResultView

pytestmark = pytest.mark.gui


class _AcceptedBundleDialog:
    """Stand-in for the modal dialog: no one is here to click Export."""

    class DialogCode:
        Accepted = 1

    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs

    def exec(self) -> int:
        return self.DialogCode.Accepted

    def selection(self) -> dict:
        return {}


def _pump_until(qapp, condition, timeout: float = 10.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        qapp.processEvents()
        if condition():
            return True
        time.sleep(0.005)
    qapp.processEvents()
    return condition()


def _orchestrator(
    tracked, monkeypatch: pytest.MonkeyPatch
) -> tuple[ExportOrchestrator, ResultView]:
    monkeypatch.setattr("kokertechdfs.ui.export_dialog.BundleExportDialog", _AcceptedBundleDialog)
    monkeypatch.setattr(exports_mod, "open_exported_file", lambda path: True)
    view = tracked(ResultView())
    orchestrator = ExportOrchestrator({"id": "bundle"}, view)
    orchestrator.set_case_context("CASE-EXPORT", "C:/cases/export")
    return orchestrator, view


def test_the_export_runs_on_a_worker_thread_and_reports_its_artifacts(
    qapp, tracked, tmp_path, monkeypatch: pytest.MonkeyPatch
):
    gui_thread = threading.get_ident()
    seen_threads: list[int] = []
    banners: list[str] = []

    def fake_export(case_dir, *, progress=None, cancelled=None, **kwargs):
        seen_threads.append(threading.get_ident())
        if progress is not None:
            progress(0, 2)
            progress(1, 2)
        time.sleep(0.2)
        if progress is not None:
            progress(2, 2)
        return {"output": str(tmp_path / "bundle.zip"), "bundle_path": str(tmp_path / "bundle.zip")}

    monkeypatch.setattr(exports_mod, "export_case_bundle", fake_export)
    orchestrator, view = _orchestrator(tracked, monkeypatch)
    probe = QTimer()
    probe.setInterval(10)
    probe.timeout.connect(lambda: banners.append(view.banner.text()))
    probe.start()

    # Not a wall-clock budget: ``bundle_export`` imports the case engine to read
    # the manifest, so a cold run of this file alone can spend most of a second
    # on the first import without a single artifact being hashed.  What the test
    # is about is dispatch — the slot returned with the export still running —
    # which a synchronous export cannot satisfy however fast the imports are.
    orchestrator.bundle_export()
    assert orchestrator.export_in_progress(), "bundle_export finished in the button's slot"
    assert "Bundle exported" not in view.banner.text(), view.banner.text()

    assert _pump_until(qapp, lambda: "Bundle exported" in view.banner.text()), view.banner.text()
    probe.stop()

    assert seen_threads and seen_threads[0] != gui_thread, "the export ran on the GUI thread"
    assert any("Exporting… (1 of 2 artifacts)" in text for text in banners), banners


def test_cancelling_an_export_publishes_nothing(qapp, tracked, tmp_path, monkeypatch):
    def fake_export(case_dir, *, progress=None, cancelled=None, **kwargs):
        if progress is not None:
            progress(0, 4)
        while not (cancelled and cancelled()):
            time.sleep(0.01)
        from dfs.core.exceptions import ExportCancelled

        raise ExportCancelled("bundle export cancelled by operator")

    monkeypatch.setattr(exports_mod, "export_case_bundle", fake_export)
    orchestrator, view = _orchestrator(tracked, monkeypatch)

    orchestrator.bundle_export()
    assert _pump_until(qapp, lambda: "Exporting" in view.banner.text()), view.banner.text()

    orchestrator.cancel_export()
    assert _pump_until(qapp, lambda: "cancel" in view.banner.text().lower()), view.banner.text()
    assert "Bundle export" not in view.banner.text() or "cancel" in view.banner.text().lower()
    assert not view.open_button.isEnabled(), "a cancelled export armed Open Report"
