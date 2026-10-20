"""Focused tests for T8 visual and export polish."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

pytestmark = pytest.mark.gui


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication


def test_matrix_rain_advances_and_pauses_when_hidden(qapp):
    from kokertechdfs.matrix.rain import MatrixRainWidget

    rain = MatrixRainWidget(seed=1)
    try:
        rain.resize(240, 120)
        rain.show()
        qapp.processEvents()
        before = rain.frame_count
        rain.advance_frame()
        assert rain.frame_count == before + 1
        assert rain.animation_timer.isActive()
        rain.hide()
        qapp.processEvents()
        assert not rain.animation_timer.isActive()
    finally:
        rain.close()


def test_boot_splash_completes_when_not_active(qapp):
    """Startup handoff cannot deadlock when Windows withholds focus."""
    from kokertechdfs.ui.splash import BootSplash

    splash = BootSplash(duration_ms=80)
    finished = []
    splash.finished.connect(lambda: finished.append(True))
    try:
        splash.show()
        splash._paused = True
        splash._advance()
        splash._advance()
        qapp.processEvents()
        assert finished == [True]
    finally:
        splash.close()


def test_boot_splash_progress_and_completion(qapp):
    from kokertechdfs.ui.splash import BootSplash

    splash = BootSplash(duration_ms=80)
    finished = []
    splash.finished.connect(lambda: finished.append(True))
    try:
        splash.show()
        qapp.processEvents()
        splash._advance()
        assert "INITIALIZING" in splash.progress_label.text()
        splash._advance()
        qapp.processEvents()
        assert splash._fade.state().name in {"Running", "Stopped"}
    finally:
        splash.close()


def test_export_result_json_uses_case_or_documents_default(monkeypatch, tmp_path: Path):
    from kokertechdfs.exports import default_export_dir, export_result

    assert default_export_dir(tmp_path / "CASE") == tmp_path / "CASE" / "exports"
    monkeypatch.setattr(
        "kokertechdfs.exports.default_export_dir", lambda _case: tmp_path / "standalone"
    )
    outcome = export_result(
        {"ok": True, "data": {"serial": "demo"}},
        "json",
        filename_stem="Device result",
    )
    output = Path(outcome["output"])
    assert outcome["format"] == "json"
    assert output.parent == tmp_path / "standalone"
    assert '"serial": "demo"' in output.read_text(encoding="utf-8")


def test_export_result_html_handles_missing_optional_values(tmp_path: Path):
    """Optional report fields must not abort desktop HTML export."""
    from jinja2.runtime import Undefined

    from kokertechdfs.exports import _default_template_root, export_result

    template_root = _default_template_root()
    outcome = export_result(
        {
            "ok": True,
            "data": {"details": {"optional": Undefined(name="optional")}},
        },
        "html",
        case_id="CASE-UNDEFINED",
        output_dir=tmp_path,
        template_root=template_root,
    )

    output = Path(outcome["output"])
    assert output.is_file()
    assert "CASE-UNDEFINED" in output.read_text(encoding="utf-8")


def test_export_result_html_populates_registered_artifact_preview(tmp_path: Path):
    """Case-backed HTML export includes registered artifacts in the preview."""
    from dfs.core.case import create_case_workspace, register_case_artifact
    from kokertechdfs.exports import export_result

    case_dir = tmp_path / "CASE-PREVIEW"
    create_case_workspace(
        case_dir=case_dir,
        case_id="CASE-PREVIEW",
        examiner="Examiner",
        title="Preview Test",
    )
    evidence = case_dir / "evidence" / "sample.json"
    evidence.write_text('{"value": 1}', encoding="utf-8")
    register_case_artifact(
        case_dir=case_dir,
        path=evidence,
        category="test-evidence",
        source_command="test export",
    )

    from kokertechdfs.exports import _default_template_root

    template_root = _default_template_root()
    outcome = export_result(
        {"ok": True, "data": {"message": "exported"}},
        "html",
        case_id="CASE-PREVIEW",
        case_dir=case_dir,
        template_root=template_root,
    )

    html = Path(outcome["output"]).read_text(encoding="utf-8")
    assert "Artifact Preview (first 25 entries)" in html
    assert "artifact-0001" in html
    assert "test-evidence" in html
    assert "evidence\\sample.json" in html or "evidence/sample.json" in html


def test_export_result_html_uses_reporting_pipeline(monkeypatch, tmp_path: Path):
    import dfs.modules.reporting.context as context_module
    import dfs.modules.reporting.html_report as html_module
    from kokertechdfs.exports import export_result

    calls = []
    monkeypatch.setattr(
        context_module, "build_report_context", lambda **kwargs: {"case_id": kwargs["case_id"]}
    )

    def fake_write(template, context, output):
        calls.append((template, context, output))
        output.write_text(f"<h1>{context['case_id']}</h1>", encoding="utf-8")

    monkeypatch.setattr(html_module, "write_html_report", fake_write)
    outcome = export_result(
        {"ok": True, "data": {"count": 1}},
        "html",
        case_id="CASE-8",
        output_dir=tmp_path,
        template_root=tmp_path,
    )
    assert outcome["format"] == "html"
    assert Path(outcome["output"]).read_text(encoding="utf-8") == "<h1>CASE-8</h1>"
    assert calls and calls[0][1]["case_id"] == "CASE-8"


def test_open_exported_file_launches_browser_directly(monkeypatch, tmp_path: Path):
    """A found desktop browser is launched with the file URL (no association)."""
    from kokertechdfs import exports

    target = tmp_path / "report.html"
    target.write_text("<h1>ok</h1>", encoding="utf-8")
    launched: list[tuple[list, dict]] = []
    monkeypatch.setattr(exports, "_find_browser", lambda: tmp_path / "browser.exe")
    monkeypatch.setattr(exports.subprocess, "Popen", lambda args, **kw: launched.append((args, kw)))

    assert exports.open_exported_file(target) is True
    args, kwargs = launched[0]
    assert args[0] == str(tmp_path / "browser.exe")
    assert args[1] == target.resolve().as_uri()
    assert kwargs.get("creationflags", 0) >= 0


def test_open_exported_file_falls_back_to_startfile(monkeypatch, tmp_path: Path):
    """No browser binary found falls back to the shell association."""
    from kokertechdfs import exports

    target = tmp_path / "report.html"
    target.write_text("<h1>ok</h1>", encoding="utf-8")
    opened: list[str] = []
    monkeypatch.setattr(exports, "_find_browser", lambda: None)
    # raising=False: os.startfile only exists on Windows; the patch must
    # create it on other platforms so the fallback path is covered everywhere.
    monkeypatch.setattr(exports.os, "startfile", lambda p: opened.append(p), raising=False)

    assert exports.open_exported_file(target) is True
    assert opened == [str(target)]


def test_open_exported_file_missing_returns_false(tmp_path: Path):
    """A missing file is reported as not opened."""
    from kokertechdfs import exports

    assert exports.open_exported_file(tmp_path / "nope.html") is False


def test_open_report_button_armed_after_export(qapp):
    """Open Report arms after an export and re-emits the output path."""
    from kokertechdfs.ui.result_view import ResultView

    view = ResultView()
    received: list[str] = []
    view.openRequested.connect(lambda path: received.append(path))

    assert not view.open_button.isEnabled()
    view.set_last_export(r"C:\case\exports\report.html")
    assert view.open_button.isEnabled()
    view.open_button.click()
    assert received == [r"C:\case\exports\report.html"]

    view.clear()
    assert not view.open_button.isEnabled()


def test_module_window_open_report_after_export(qapp, monkeypatch, tmp_path: Path):
    """Exporting auto-opens the report and arms the Open Report button."""
    import kokertechdfs.exports as exports_mod
    from kokertechdfs.ui.export_dialog import ExportFormatDialog
    from kokertechdfs.ui.module_window import ModuleWindow

    # Mock the dialog to auto-accept with the chosen format
    class FakeFormatDialog:
        DialogCode = ExportFormatDialog.DialogCode

        def __init__(self, *args, **kwargs):
            self._format = kwargs.get("default_format", "json")
            self._path = str(tmp_path / f"core_export.{self._format}")

        def exec(self):
            return self.DialogCode.Accepted

        def selection(self):
            return self._format, self._path

    import kokertechdfs.ui.export_dialog as ed_mod

    monkeypatch.setattr(ed_mod, "ExportFormatDialog", FakeFormatDialog)

    module = {
        "id": "core",
        "label": "Core",
        "actions": [
            {
                "id": "core.report",
                "label": "Report",
                "fields": [],
                "requires_device": False,
                "confirm": False,
                "hidden": False,
                "capability": None,
            },
        ],
    }
    window = ModuleWindow(module, lambda action_id, params: {"ok": True, "data": {}})
    window._last_result = {
        "ok": True,
        "data_json": '{"evidence_count": 0, "chain_summary": {}}',
    }
    target = tmp_path / "core_export.html"

    monkeypatch.setattr(
        exports_mod,
        "export_result",
        lambda *args, **kwargs: {"format": "html", "output": str(target), "degraded": False},
    )
    opened: list[str] = []
    monkeypatch.setattr(exports_mod, "open_exported_file", lambda path: opened.append(path) or True)

    view = window.result_view
    assert not view.open_button.isEnabled()
    window._export_result("html")
    # Auto-opened immediately after the export, and the button is armed.
    assert opened == [str(target)]
    assert view.open_button.isEnabled()

    opened.clear()
    view.open_button.click()
    assert opened == [str(target)]
    window.close()


def test_result_view_enables_export_buttons_only_for_success(qapp):
    from kokertechdfs.ui.result_view import ResultView

    view = ResultView()
    try:
        assert all(not button.isEnabled() for button in view.export_buttons.values())
        view.show_result({"ok": False, "error": "failed"})
        assert all(not button.isEnabled() for button in view.export_buttons.values())
        view.show_result({"ok": True, "data": {"answer": 42}})
        assert set(view.export_buttons) == {"json", "html", "pdf"}
        assert all(button.isEnabled() for button in view.export_buttons.values())
    finally:
        view.close()
