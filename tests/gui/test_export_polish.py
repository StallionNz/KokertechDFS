"""Tests for export polish: format dialog, bundle dialog, progress, and bundle button."""

from __future__ import annotations

from pathlib import Path

import pytest

from kokertechdfs.ui.export_dialog import (
    BundleExportDialog,
    ExportFormatDialog,
)
from kokertechdfs.ui.result_view import ResultView

pytestmark = pytest.mark.gui


class TestExportFormatDialog:
    """Format dialog shows format selector and path preview."""

    def test_default_json_format(self, qapp) -> None:
        dlg = ExportFormatDialog(filename_stem="core")
        assert dlg._format == "json"
        assert "core_" in dlg._path_edit.text()
        assert dlg._path_edit.text().endswith(".json")
        dlg.close()

    def test_format_change_updates_preview(self, qapp) -> None:
        dlg = ExportFormatDialog(filename_stem="net")
        dlg._format_combo.setCurrentText("HTML")
        assert dlg._format == "html"
        assert dlg._path_edit.text().endswith(".html")
        dlg.close()

    def test_selection_returns_tuple(self, qapp) -> None:
        dlg = ExportFormatDialog(filename_stem="creds", default_format="pdf")
        fmt, path = dlg.selection()
        assert fmt == "pdf"
        assert "creds_" in path
        assert path.endswith(".pdf")
        dlg.close()

    def test_case_dir_in_path(self, qapp, tmp_path: Path) -> None:
        dlg = ExportFormatDialog(filename_stem="x", case_dir=str(tmp_path))
        assert str(tmp_path) in dlg._path_edit.text()
        assert "/exports/" in dlg._path_edit.text().replace("\\", "/")
        dlg.close()

    def test_standalone_path_when_no_case(self, qapp) -> None:
        dlg = ExportFormatDialog(filename_stem="y")
        assert "KokertechDFS" in dlg._path_edit.text()
        dlg.close()

    def test_accessible_names_present(self, qapp) -> None:
        dlg = ExportFormatDialog(filename_stem="test")
        assert dlg._format_combo.accessibleName() == "Export format selector"
        assert dlg._path_edit.accessibleName() == "Export output path preview"
        dlg.close()


class TestBundleExportDialog:
    """Bundle dialog shows filters and returns selected values."""

    def test_empty_filters_all_none(self, qapp, tmp_path: Path) -> None:
        dlg = BundleExportDialog(case_dir=tmp_path)
        result = dlg.selection()
        assert result["categories"] is None
        assert result["device_serials"] is None
        assert result["source_commands"] is None
        assert result["include_registered_artifacts"] is False
        dlg.close()

    def test_devices_only_no_categories(self, qapp, tmp_path: Path) -> None:
        """Devices without categories must not raise NameError."""
        dlg = BundleExportDialog(
            case_dir=tmp_path,
            available_devices=["emulator-5554"],
        )
        assert dlg._category_list is None
        assert dlg._device_list is not None
        assert dlg._device_list.count() == 1
        dlg.close()

    def test_category_selection(self, qapp, tmp_path: Path) -> None:
        dlg = BundleExportDialog(
            case_dir=tmp_path,
            available_categories=["credentials", "device", "network"],
        )
        # Select "credentials"
        for i in range(dlg._category_list.count()):
            if dlg._category_list.item(i).text() == "credentials":
                dlg._category_list.item(i).setSelected(True)
                break
        result = dlg.selection()
        assert result["categories"] == ["credentials"]
        dlg.close()

    def test_device_selection(self, qapp, tmp_path: Path) -> None:
        dlg = BundleExportDialog(
            case_dir=tmp_path,
            available_devices=["emulator-5554", "192.168.1.100:5555"],
        )
        for i in range(dlg._device_list.count()):
            if dlg._device_list.item(i).text() == "emulator-5554":
                dlg._device_list.item(i).setSelected(True)
                break
        result = dlg.selection()
        assert result["device_serials"] == ["emulator-5554"]
        dlg.close()

    def test_include_artifacts_toggle(self, qapp, tmp_path: Path) -> None:
        dlg = BundleExportDialog(case_dir=tmp_path)
        assert dlg.selection()["include_registered_artifacts"] is False
        dlg._include_artifacts.setChecked(True)
        assert dlg.selection()["include_registered_artifacts"] is True
        dlg.close()

    def test_source_command_selection(self, qapp, tmp_path: Path) -> None:
        dlg = BundleExportDialog(
            case_dir=tmp_path,
            available_commands=["adb pull", "frida attach"],
        )
        for i in range(dlg._command_list.count()):
            if dlg._command_list.item(i).text() == "adb pull":
                dlg._command_list.item(i).setSelected(True)
                break
        result = dlg.selection()
        assert result["source_commands"] == ["adb pull"]
        dlg.close()

    def test_case_name_in_label(self, qapp, tmp_path: Path) -> None:
        dlg = BundleExportDialog(case_dir=tmp_path)
        assert dlg.windowTitle() == "Export Case Bundle"
        dlg.close()

    def test_accessible_names_present(self, qapp, tmp_path: Path) -> None:
        dlg = BundleExportDialog(
            case_dir=tmp_path,
            available_categories=["credentials"],
            available_devices=["emulator-5554"],
            available_commands=["adb pull"],
        )
        assert dlg._category_list.accessibleName() == "Categories"
        assert dlg._device_list.accessibleName() == "Devices"
        assert dlg._command_list.accessibleName() == "Source commands"
        assert dlg._include_artifacts.accessibleName() == "Include registered artifacts"
        dlg.close()
        dlg.close()


class TestResultViewBundleButton:
    """ResultView has an Export Bundle button."""

    def test_bundle_button_exists(self, qapp) -> None:
        view = ResultView()
        assert view.bundle_button is not None
        assert "Bundle" in view.bundle_button.text()

    def test_bundle_button_disabled_by_default(self, qapp) -> None:
        view = ResultView()
        assert view.bundle_button.isEnabled() is False

    def test_set_bundle_enabled(self, qapp) -> None:
        view = ResultView()
        view.set_bundle_enabled(True)
        assert view.bundle_button.isEnabled() is True
        view.set_bundle_enabled(False)
        assert view.bundle_button.isEnabled() is False

    def test_bundle_signal_emitted(self, qapp) -> None:
        view = ResultView()
        emitted = []
        view.bundleExportRequested.connect(lambda: emitted.append(True))
        view.set_bundle_enabled(True)
        view.bundle_button.click()
        assert len(emitted) == 1
