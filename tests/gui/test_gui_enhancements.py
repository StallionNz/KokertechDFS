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
            assert len(dlg._consolidated_result["stages"]) == 4
            assert "device_profile" in dlg._consolidated_result["stages"]
            assert dlg._consolidated_result["stages"]["device_profile"]["ok"] is True
        finally:
            dlg.close()

    def test_all_failed_stages_report_a_failure(self, qapp) -> None:
        """A run whose stages all failed must not read as a completed run."""

        def failing_callback(action_id: str, params: dict) -> dict:
            return {"ok": False, "error": "device offline"}

        dlg = TriageWizardDialog(failing_callback, "TARGET_FAIL")
        try:
            dlg._start_triage()
            assert dlg._worker is not None
            dlg._worker.wait(5000)
            QCoreApplication.processEvents()

            status = dlg._status_label.text()
            assert "✅" not in status
            assert "failed" in status.lower()
            assert "5 stage(s)" in status or "stages" in status.lower()
        finally:
            dlg.close()

    def test_partial_failure_names_the_failed_stage(self, qapp) -> None:
        """A mixed run names what failed instead of claiming success."""

        def mixed_callback(action_id: str, params: dict) -> dict:
            if action_id == "credentials.wifi":
                return {"ok": False, "error": "su: not found"}
            return {"ok": True, "mock_data": action_id}

        dlg = TriageWizardDialog(mixed_callback, "TARGET_MIXED")
        try:
            dlg._start_triage()
            assert dlg._worker is not None
            dlg._worker.wait(5000)
            QCoreApplication.processEvents()

            status = dlg._status_label.text()
            assert "✅" not in status
            assert "⚠️" in status
            assert "Wi-Fi & Network Credentials" in status
        finally:
            dlg.close()

    def test_closing_the_dialog_sets_the_cancel_flag(self, qapp) -> None:
        """The title-bar X must cancel, not just hide the dialog."""
        dlg = TriageWizardDialog(lambda action_id, params: {"ok": True}, "TARGET_CLOSE")
        try:
            dlg.close()
            assert dlg._cancelled is True
        finally:
            dlg.deleteLater()

    def test_a_cancelled_run_writes_no_summary(self, qapp, tmp_path) -> None:
        """A cancelled acquisition leaves nothing in the case."""
        dlg = TriageWizardDialog(
            lambda action_id, params: {"ok": True}, "TARGET_CANCELLED", case_dir=str(tmp_path)
        )
        try:
            dlg._cancelled = True
            dlg._on_all_completed({"cancelled": True, "stages": {}})

            assert "cancelled" in dlg._status_label.text().lower()
            assert list(tmp_path.glob("triage_summary_*.json")) == []
        finally:
            dlg.close()

    def test_a_successful_run_registers_the_summary_in_the_case(self, qapp, tmp_path) -> None:
        """The summary it writes must enter the manifest it claims to be saved in."""
        from dfs.core.case import create_case_workspace

        case_dir = tmp_path / "case"
        create_case_workspace(
            case_dir=case_dir, case_id="CASE-TRIAGE", examiner="Examiner", title="Triage"
        )
        dlg = TriageWizardDialog(
            lambda action_id, params: {"ok": True},
            "TARGET_04",
            case_dir=str(case_dir),
        )
        try:
            dlg._start_triage()
            assert dlg._worker is not None
            dlg._worker.wait(5000)
            QCoreApplication.processEvents()

            summary = case_dir / "triage_summary_TARGET_04.json"
            assert summary.is_file()
            manifest = json.loads((case_dir / "case_manifest.json").read_text(encoding="utf-8"))
            assert any(
                artifact.get("category") == "triage-summary"
                for artifact in manifest.get("artifacts", [])
            )
        finally:
            dlg.close()

    def test_a_registration_failure_is_reported_not_logged_as_saved(
        self, qapp, tmp_path, monkeypatch
    ) -> None:
        """A summary that never reached the manifest must not claim it did."""
        import dfs.core._case_artifacts as artifacts
        from dfs.core.case import create_case_workspace

        case_dir = tmp_path / "case"
        create_case_workspace(
            case_dir=case_dir, case_id="CASE-TRIAGE-FAIL", examiner="Examiner", title="Triage"
        )

        def refuse(**kwargs):
            raise OSError("manifest is read-only")

        monkeypatch.setattr(artifacts, "register_case_artifact", refuse)
        dlg = TriageWizardDialog(
            lambda action_id, params: {"ok": True},
            "TARGET_05",
            case_dir=str(case_dir),
        )
        try:
            dlg._start_triage()
            assert dlg._worker is not None
            dlg._worker.wait(5000)
            QCoreApplication.processEvents()

            log_text = dlg._log_terminal.toPlainText()
            assert "could not register" in log_text
            assert "manifest is read-only" in log_text
            assert "Auto-saved and registered" not in log_text
            # The file itself is still written: the operator has the summary.
            assert (case_dir / "triage_summary_TARGET_05.json").is_file()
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


def test_every_triage_stage_dispatches_an_action_that_exists() -> None:
    """A wizard stage that names no handler fails every run it is part of."""
    from dfs_headless_cli.tui_callback import build_action_registry

    known = {action.id for action in build_action_registry().actions()}
    missing = [stage.action_id for stage in TRIAGE_STAGES if stage.action_id not in known]

    assert missing == []


def test_a_tcp_serial_still_writes_and_registers_the_triage_summary(qapp, tmp_path) -> None:
    """An ADB-over-TCP serial is 'host:port'; ':' is illegal in a Windows filename."""
    from dfs.core.case import create_case_workspace, load_case_manifest

    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="CASE-TCP", examiner="E", title="T")
    dlg = TriageWizardDialog(
        lambda _action, _params: {"ok": True},
        "192.168.1.5:5555",
        case_id="CASE-TCP",
        case_dir=str(case_dir),
    )
    try:
        dlg._write_summary({"stages": {"device_profile": {"ok": True}}}, case_dir)
    finally:
        dlg.close()

    written = list(case_dir.glob("triage_summary_*"))
    assert len(written) == 1, written
    assert ":" not in written[0].name
    assert "triage-summary" in [item.category for item in load_case_manifest(case_dir).artifacts]
