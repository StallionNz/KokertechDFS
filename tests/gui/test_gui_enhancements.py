"""Automated tests for GUI enhancements:
- Theme Engine & Zoom Scaling
- Forensic ResultView (Table, Hex, Filter, Evidence Flagging)
- Device Telemetry & Quick Actions
- Rapid Triage Wizard
- Background Job Monitor
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest
from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QLabel

from kokertechdfs.theme.qss import build_stylesheet
from kokertechdfs.theme.tokens import FONT_SIZE_MD, THEMES, get_current_theme, set_theme
from kokertechdfs.ui.device_panel import DevicePanel, DeviceRow
from kokertechdfs.ui.device_summary import DeviceSummaryCard
from kokertechdfs.ui.job_monitor import JobMonitorWidget
from kokertechdfs.ui.result_view import ResultView, _format_hex_dump
from kokertechdfs.ui.settings_dialog import SettingsDialog
from kokertechdfs.ui.triage_wizard import TRIAGE_STAGES, TriageWizardDialog

pytestmark = pytest.mark.gui


class TestThemeEngine:
    """Tests for multi-palette theme engine and dynamic zoom styling."""

    def test_theme_registration_and_switching(self) -> None:
        assert "matrix" in THEMES
        assert "slate" in THEMES
        assert "courtroom_light" in THEMES

        set_theme("courtroom_light")
        assert get_current_theme() == "courtroom_light"

        set_theme("matrix")
        assert get_current_theme() == "matrix"

    def test_build_stylesheet_palettes_and_zoom(self) -> None:
        qss_matrix = build_stylesheet("matrix", 1.0)
        assert "#00ff41" in qss_matrix.lower()

        qss_courtroom = build_stylesheet("courtroom_light", 1.25)
        assert "#ffffff" in qss_courtroom.lower() or "#1a2530" in qss_courtroom.lower()
        # Verify zoom scaling affected base font size (FONT_SIZE_MD * 1.25)
        expected_size = f"{int(FONT_SIZE_MD * 1.25)}px"
        assert expected_size in qss_courtroom

    def test_settings_dialog_theme_and_zoom_signals(self, qapp) -> None:
        dlg = SettingsDialog(current_theme="matrix", current_zoom=1.0)
        theme_mock = MagicMock()
        zoom_mock = MagicMock()
        dlg.themeChanged.connect(theme_mock)
        dlg.zoomChanged.connect(zoom_mock)

        # Select forensic slate (index 1)
        dlg.theme_combo.setCurrentIndex(1)
        # Select 125% zoom (index 2)
        dlg.zoom_combo.setCurrentIndex(2)

        # Click OK / accept
        dlg._accept_settings()
        theme_mock.assert_called_with("slate")
        zoom_mock.assert_called_with(1.25)


class TestResultViewEnhancements:
    """Tests for ResultView table grid, hex inspector, filtering, and evidence bookmarking."""

    def test_list_of_dicts_activates_table_view(self, qapp) -> None:
        view = ResultView()
        try:
            records = [
                {"ssid": "HomeWiFi", "bssid": "00:11:22:33:44:55", "psk": "secret123"},
                {"ssid": "OfficeWiFi", "bssid": "AA:BB:CC:DD:EE:FF", "psk": "officePass"},
            ]
            view.show_result({"ok": True, "data_json": json.dumps(records)})

            # Table button should be enabled and table populated
            assert view.mode_table_btn.isEnabled() is True
            assert view.data_table.rowCount() == 2
            assert view.data_table.columnCount() == 3

            # Switch to Table view
            view.mode_table_btn.click()
            assert view._tree_stack.currentIndex() == 2
            assert view.data_table.item(0, 0).text() == "HomeWiFi"
        finally:
            view.close()

    def test_mode_switching_between_tree_table_hex(self, qapp) -> None:
        view = ResultView()
        try:
            records = [{"key": "val1"}, {"key": "val2"}]
            view.show_result({"ok": True, "data_json": json.dumps(records)})

            # Switch to Tree
            view.mode_tree_btn.click()
            assert view._tree_stack.currentIndex() == 1

            # Switch to Hex
            view.mode_hex_btn.click()
            assert view._tree_stack.currentIndex() == 3
            assert len(view.hex_view.toPlainText()) > 0

            # Switch back to Table
            view.mode_table_btn.click()
            assert view._tree_stack.currentIndex() == 2
        finally:
            view.close()

    def test_hex_dump_formatting(self) -> None:
        raw_bytes = b"Hello, Forensics!"
        formatted = _format_hex_dump(raw_bytes)
        assert "00000000  48 65 6c 6c 6f 2c 20 46" in formatted.lower()
        assert "|Hello, Forensics|" in formatted
        assert "|!|" in formatted

    def test_filter_search(self, qapp) -> None:
        view = ResultView()
        try:
            records = [
                {"user": "alice", "role": "admin"},
                {"user": "bob", "role": "investigator"},
            ]
            view.show_result({"ok": True, "data_json": json.dumps(records)})
            assert view.data_table.isRowHidden(0) is False
            assert view.data_table.isRowHidden(1) is False

            view.search_filter.setText("alice")
            assert view.data_table.isRowHidden(0) is False
            assert view.data_table.isRowHidden(1) is True

            view.search_filter.setText("")
            assert view.data_table.isRowHidden(0) is False
            assert view.data_table.isRowHidden(1) is False
        finally:
            view.close()

    def test_flag_evidence_signal(self, qapp) -> None:
        view = ResultView()
        try:
            flag_mock = MagicMock()
            view.evidenceFlagged.connect(flag_mock)
            view.set_case_active(True)  # the control is disabled without a case
            view.show_result({"ok": True, "data_json": json.dumps({"incident": "exfiltration"})})

            view.flag_evidence_btn.click()
            assert flag_mock.called
            evidence_dict = flag_mock.call_args[0][0]
            assert "data" in evidence_dict
            assert evidence_dict["data"] == {"incident": "exfiltration"}
        finally:
            view.close()


class TestDeviceTelemetryAndQuickActions:
    """Tests for device telemetry metadata and quick triage actions."""

    def test_device_row_telemetry_fields(self) -> None:
        row = DeviceRow(
            serial="SN12345",
            model="Pixel 8 Pro",
            adb_state="device",
            state="online",
            device="husky",
            transport_id="2",
            android_version="14",
            sdk_api="34",
            security_patch="2024-03-05",
            root_status="Enforcing",
            battery_level="85%",
        )
        assert row.android_version == "14"
        assert row.sdk_api == "34"
        assert row.security_patch == "2024-03-05"
        assert row.root_status == "Enforcing"
        assert row.battery_level == "85%"

    def test_device_summary_card_shows_telemetry_sections(self, qapp) -> None:
        card = DeviceSummaryCard()
        row = DeviceRow(
            serial="SN9999",
            model="Galaxy S23",
            adb_state="device",
            state="online",
            device="dm1q",
            transport_id="3",
            android_version="14",
            sdk_api="34",
            security_patch="2024-05-01",
            root_status="Rooted",
            battery_level="92%",
        )
        card.set_device(row)

        labels = card.findChildren(QLabel)
        texts = [lbl.text() for lbl in labels]
        assert any("SYSTEM & OS" in t for t in texts)
        assert any("STATUS & POWER" in t for t in texts)
        assert any("Rooted" in t for t in texts)
        assert any("92%" in t for t in texts)

    def test_device_panel_quick_actions_signals(self, qapp) -> None:
        panel = DevicePanel()
        try:
            action_mock = MagicMock()
            panel.quickActionTriggered.connect(action_mock)

            # Initially with no selected device, quick actions widget should be hidden
            assert panel._quick_actions_widget.isHidden() is True

            # Set and select a device via refresh completion and list selection
            row = DeviceRow(
                serial="emulator-5554",
                model="sdk_gphone",
                adb_state="device",
                state="online",
                device="generic",
                transport_id="1",
            )
            panel._on_refresh_completed(([row], None))
            panel._list.setCurrentRow(0)
            assert panel._quick_actions_widget.isHidden() is False

            panel._screenshot_btn.click()
            action_mock.assert_called_with("screenshot", "emulator-5554")

            panel._logcat_btn.click()
            action_mock.assert_called_with("logcat", "emulator-5554")
        finally:
            panel.close()


class TestTriageWizardDialog:
    """Tests for rapid batch triage execution dialog."""

    def test_wizard_stage_execution(self, qapp) -> None:
        def mock_callback(action_id: str, params: dict) -> dict:
            return {"ok": True, "mock_data": f"result_for_{action_id}"}

        dlg = TriageWizardDialog(mock_callback, "TARGET_PHONE_01")
        try:
            assert len(dlg._stage_checkboxes) == len(TRIAGE_STAGES)
            # Run the triage
            dlg._start_triage()
            assert dlg._worker is not None
            # Wait for thread to finish and process Qt events
            dlg._worker.wait(5000)
            QCoreApplication.processEvents()

            assert dlg._progress_bar.value() == 100
            assert "completed" in dlg._status_label.text().lower()
            assert dlg._consolidated_result is not None
            assert len(dlg._consolidated_result["stages"]) == 5
            assert "device_profile" in dlg._consolidated_result["stages"]
            assert dlg._consolidated_result["stages"]["device_profile"]["ok"] is True
        finally:
            dlg.close()


class TestJobMonitor:
    """Tests for central background job queue monitor."""

    def test_job_item_and_widget_workflow(self, qapp) -> None:
        monitor = JobMonitorWidget()
        try:
            monitor.register_job("job_1", "device.info", "SN123")

            assert monitor._table.rowCount() == 1
            assert monitor._table.item(0, 0).text() == "job_1"
            assert monitor._table.item(0, 1).text() == "device.info"
            assert monitor._table.item(0, 3).text() == "RUNNING"

            # Update job to completed
            monitor.update_job("job_1", ok=True, result={"ok": True})
            assert monitor._table.item(0, 3).text() == "COMPLETED"

            # Add another running job
            monitor.register_job("job_2", "extraction.location", "SN123")
            assert monitor._table.rowCount() == 2

            # Clear completed jobs
            monitor.clear_completed()
            assert monitor._table.rowCount() == 1
            remaining = monitor._table.item(0, 0)
            assert remaining.text() == "job_2"
        finally:
            monitor.close()
