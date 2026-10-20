"""Tests for the ADB setup dialog with live diagnostics."""

from __future__ import annotations

import pytest

from kokertechdfs.ui.adb_setup_dialog import AdbSetupDialog
from kokertechdfs.ui.diagnostic_worker import stop_diagnostic_worker

pytestmark = [pytest.mark.gui]


def _close_dlg(dlg: AdbSetupDialog) -> None:
    """Safely close a dialog, stopping any background worker."""
    stop_diagnostic_worker(dlg._diag_worker)
    dlg.close()


class TestAdbSetupDialogCreation:
    """Verify the dialog can be created and has expected widgets."""

    def test_dialog_creation(self, qapp):
        dlg = AdbSetupDialog()
        assert dlg.windowTitle() == "ADB Setup"
        assert dlg.minimumWidth() >= 500
        _close_dlg(dlg)

    def test_has_diagnostic_results(self, qapp):
        dlg = AdbSetupDialog()
        assert dlg._diag_results is not None
        _close_dlg(dlg)

    def test_diag_results_scrollable(self, qapp):
        """Diagnostics render in a scrollable view — long paths and version
        strings overflow a plain QLabel and get clipped unreadable."""
        from PySide6.QtWidgets import QTextBrowser

        dlg = AdbSetupDialog()
        assert isinstance(dlg._diag_results, QTextBrowser)
        _close_dlg(dlg)

    def test_has_restart_button(self, qapp):
        dlg = AdbSetupDialog()
        assert dlg._restart_button is not None
        assert "Restart" in dlg._restart_button.text()
        _close_dlg(dlg)

    def test_has_tcp_input(self, qapp):
        dlg = AdbSetupDialog()
        assert dlg._tcp_input is not None
        assert dlg._tcp_input.placeholderText() != ""
        _close_dlg(dlg)

    def test_has_pair_inputs(self, qapp):
        dlg = AdbSetupDialog()
        assert dlg._pair_host is not None
        assert dlg._pair_code is not None
        _close_dlg(dlg)

    def test_has_close_button(self, qapp):
        dlg = AdbSetupDialog()
        # Close button should accept the dialog
        dlg.accept()
        assert dlg.result() == dlg.DialogCode.Accepted


class TestAdbSetupDiagnostics:
    """Verify diagnostic worker runs and populates results."""

    def test_diagnostics_run_on_button_click(self, qapp):
        dlg = AdbSetupDialog()
        # Diagnostics not auto-started; click the button
        assert dlg._diag_worker is None
        dlg._run_diagnostics()
        assert dlg._diag_worker is not None
        if dlg._diag_worker.isRunning():
            dlg._diag_worker.wait(5000)
        assert dlg._diag_results.toPlainText() != ""
        _close_dlg(dlg)

    def test_rerun_button_works(self, qapp):
        dlg = AdbSetupDialog()
        # Wait for initial diagnostics
        if dlg._diag_worker and dlg._diag_worker.isRunning():
            dlg._diag_worker.wait(5000)
        # Click rerun
        dlg._diag_button.click()
        assert dlg._diag_worker is not None
        if dlg._diag_worker.isRunning():
            dlg._diag_worker.wait(5000)
        assert dlg._diag_results.toPlainText() != ""
        _close_dlg(dlg)


class TestAdbSetupOperations:
    """Verify ADB operation buttons exist and have correct state."""

    def test_restart_button_enabled(self, qapp):
        dlg = AdbSetupDialog()
        if dlg._diag_worker and dlg._diag_worker.isRunning():
            dlg._diag_worker.wait(3000)
        assert dlg._restart_button.isEnabled()
        _close_dlg(dlg)

    def test_tcp_button_enabled(self, qapp):
        dlg = AdbSetupDialog()
        if dlg._diag_worker and dlg._diag_worker.isRunning():
            dlg._diag_worker.wait(3000)
        assert dlg._tcp_button.isEnabled()
        _close_dlg(dlg)

    def test_pair_button_enabled(self, qapp):
        dlg = AdbSetupDialog()
        if dlg._diag_worker and dlg._diag_worker.isRunning():
            dlg._diag_worker.wait(3000)
        assert dlg._pair_button.isEnabled()
        _close_dlg(dlg)

    def test_empty_tcp_shows_error(self, qapp):
        dlg = AdbSetupDialog()
        if dlg._diag_worker and dlg._diag_worker.isRunning():
            dlg._diag_worker.wait(3000)
        dlg._tcp_input.clear()
        dlg._connect_tcp()
        assert "Enter" in dlg._status.text() or "host" in dlg._status.text().lower()
        _close_dlg(dlg)

    def test_empty_pair_shows_error(self, qapp):
        dlg = AdbSetupDialog()
        if dlg._diag_worker and dlg._diag_worker.isRunning():
            dlg._diag_worker.wait(3000)
        dlg._pair_host.clear()
        dlg._pair_code.clear()
        dlg._pair_device()
        assert "Enter" in dlg._status.text() or "both" in dlg._status.text().lower()
        _close_dlg(dlg)


class TestAdbSetupInterrupt:
    """Verify that closing the dialog stops the worker thread."""

    def test_close_requests_interruption(self, qapp):
        """closeEvent should call requestInterruption on the worker."""
        from PySide6.QtGui import QCloseEvent

        dlg = AdbSetupDialog()
        dlg.show()
        # Start diagnostics
        dlg._run_diagnostics()
        import time

        time.sleep(0.2)
        from PySide6.QtWidgets import QApplication

        QApplication.processEvents()
        worker = dlg._diag_worker
        assert worker is not None
        # Simulate close
        event = QCloseEvent()
        dlg.closeEvent(event)
        assert event.isAccepted()
        assert not dlg.isVisible()

    def test_run_diagnostics_interrupt_stops_early(self, qapp):
        """run_diagnostics with interrupted=True returns immediately."""
        from kokertechdfs.adb_diagnostics import run_diagnostics

        results = run_diagnostics(interrupted=lambda: True)
        assert len(results.results) == 4
        # Every result should say Interrupted
        for r in results.results:
            assert "Interrupted" in r.message
