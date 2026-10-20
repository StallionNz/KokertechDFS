"""Tests for the DEMO watermark across the GUI."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from PySide6.QtWidgets import QMessageBox

from kokertechdfs.ui.main_window import MainWindow
from kokertechdfs.ui.module_window import ModuleWindow

pytestmark = pytest.mark.gui


SAMPLE_MODULE = {
    "id": "core",
    "label": "Core",
    "actions": [{"id": "core.health", "label": "Health Check"}],
}

CATALOG = {"modules": [SAMPLE_MODULE]}


@pytest.fixture()
def main_window(qapp):
    """Create a MainWindow with a simple catalog."""
    win = MainWindow(catalog=CATALOG)
    yield win
    win.shutdown()


# -- Header / status bar labels ----------------------------------------------


class TestDemoLabels:
    """DEMO badge appears in header and status bar when demo mode is active."""

    def test_header_label_hidden_by_default(self, main_window: MainWindow) -> None:
        assert main_window._header.demo_label.isHidden() is True

    def test_status_bar_label_hidden_by_default(self, main_window: MainWindow) -> None:
        assert main_window._status_bar._demo_label.isHidden() is True

    def test_labels_shown_when_demo_mode_entered(self, main_window: MainWindow) -> None:
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            main_window._device_panel._enter_demo_mode()
        assert main_window._header.demo_label.isHidden() is False
        assert main_window._status_bar._demo_label.isHidden() is False

    def test_labels_hidden_when_device_panel_not_in_demo(self, main_window: MainWindow) -> None:
        """Labels stay hidden if demo mode was never entered."""
        assert main_window._header.demo_label.isHidden() is True
        assert main_window._status_bar._demo_label.isHidden() is True


# -- Module window watermark -------------------------------------------------


class TestModuleWindowDemoWatermark:
    """Module window title shows [DEMO] prefix when demo mode is on."""

    def test_window_title_no_prefix_by_default(self) -> None:
        win = ModuleWindow(SAMPLE_MODULE, lambda aid, p: {"ok": True})
        assert win.windowTitle() == "Core"
        win.close()

    def test_window_title_prefixed_when_demo(self) -> None:
        win = ModuleWindow(SAMPLE_MODULE, lambda aid, p: {"ok": True})
        win.set_demo_mode(True)
        assert win.windowTitle() == "[DEMO] Core"
        win.close()

    def test_window_title_unprefixed_after_demo_off(self) -> None:
        win = ModuleWindow(SAMPLE_MODULE, lambda aid, p: {"ok": True})
        win.set_demo_mode(True)
        win.set_demo_mode(False)
        assert win.windowTitle() == "Core"
        win.close()

    def test_demo_mode_flag_set(self) -> None:
        win = ModuleWindow(SAMPLE_MODULE, lambda aid, p: {"ok": True})
        assert win._demo_mode is False
        win.set_demo_mode(True)
        assert win._demo_mode is True
        win.close()


# -- Export filename prefix --------------------------------------------------


class TestDemoExportFilename:
    """Exports in demo mode get a DEMO_ prefix on the filename stem."""

    def test_demo_export_has_prefix(self, tmp_path) -> None:
        from kokertechdfs.exports import export_result

        result = {"ok": True, "data": {"key": "value"}}
        outcome = export_result(
            result,
            "json",
            output_dir=tmp_path,
            filename_stem="core",
            demo=True,
        )
        assert "DEMO_core_" in outcome["output"]

    def test_normal_export_no_prefix(self, tmp_path) -> None:
        from kokertechdfs.exports import export_result

        result = {"ok": True, "data": {"key": "value"}}
        outcome = export_result(
            result,
            "json",
            output_dir=tmp_path,
            filename_stem="core",
            demo=False,
        )
        # Should NOT have DEMO_ prefix
        assert "DEMO_" not in outcome["output"].split("/")[-1]
