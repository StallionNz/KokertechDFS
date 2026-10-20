"""ADB Setup dialog with live diagnostics and connection tools.

Combines the diagnostic checks from ``adb_diagnostics`` with actionable
ADB operations (restart server, connect TCP/IP, pair wireless) in a
single modal dialog.

Opened from the Device Panel's "ADB setup" button.

Usage::

    from kokertechdfs.ui.adb_setup_dialog import AdbSetupDialog

    dlg = AdbSetupDialog(parent=main_window)
    dlg.exec()
"""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from kokertechdfs.theme.tokens import COLORS, FONT_FAMILY_MONO
from kokertechdfs.ui.diagnostic_worker import DiagnosticWorker, stop_diagnostic_worker
from kokertechdfs.ui.fade_in_dialog import FadeInDialogMixin

_MONO = f"font-family: {FONT_FAMILY_MONO};"


class AdbSetupDialog(FadeInDialogMixin, QDialog):
    """ADB setup dialog with live diagnostics and connection tools.

    Shows:
    1. Live diagnostic panel (ADB binary, server, devices, drivers)
    2. Restart ADB server button
    3. Connect via TCP/IP (host:port input)
    4. Pair wireless device (host + pairing code)
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("ADB Setup")
        self.setMinimumSize(560, 560)
        self.resize(640, 680)
        self._diag_worker: DiagnosticWorker | None = None
        self._build_ui()
        # Diagnostics run on first button click, not auto-started,
        # to avoid QThread lifecycle issues in test environments.

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(12)
        root.setContentsMargins(20, 20, 20, 20)

        # --- Header ---
        header = QLabel("ADB Setup & Diagnostics")
        header.setStyleSheet(
            f"color: {COLORS['accent']}; font-size: 16px; font-weight: bold; {_MONO}"
        )
        root.addWidget(header)

        # --- Diagnostic panel ---
        diag_frame = QFrame()
        diag_frame.setStyleSheet(
            f"QFrame {{ background: {COLORS['bg_surface']}; "
            f"border: 1px solid {COLORS['border']}; border-radius: 6px; }}"
        )
        diag_layout = QVBoxLayout(diag_frame)
        diag_layout.setSpacing(6)
        diag_layout.setContentsMargins(12, 10, 12, 10)

        diag_title = QLabel("Diagnostics")
        diag_title.setStyleSheet(
            f"color: {COLORS['accent']}; font-size: 13px; font-weight: bold; {_MONO}"
        )
        diag_layout.addWidget(diag_title)

        # Scrollable read-only view: diagnostic output (long paths, version
        # strings, multi-check results) overflows a plain QLabel, clipping
        # text the operator needs to read.
        self._diag_results = QTextBrowser()
        self._diag_results.setOpenExternalLinks(False)
        self._diag_results.setMaximumHeight(150)
        self._diag_results.setStyleSheet(
            f"QTextBrowser {{ color: {COLORS['text_primary']}; "
            f"background: {COLORS['bg_base']}; "
            f"border: 1px solid {COLORS['border']}; border-radius: 4px; "
            f"font-size: 12px; {_MONO} padding: 6px; }}"
        )
        diag_layout.addWidget(self._diag_results)

        self._diag_hint = QLabel("")
        self._diag_hint.setWordWrap(True)
        self._diag_hint.setStyleSheet(f"color: {COLORS['warning']}; font-size: 11px; {_MONO}")
        diag_layout.addWidget(self._diag_hint)

        btn_row = QHBoxLayout()
        self._diag_button = QPushButton("Run Diagnostics")
        self._diag_button.setStyleSheet(
            f"QPushButton {{ color: {COLORS['accent']}; background: transparent; "
            f"border: 1px solid {COLORS['accent']}; border-radius: 4px; "
            f"padding: 4px 12px; font-size: 12px; {_MONO}}} "
            f"QPushButton:hover {{ background: {COLORS['accent']}22; }}"
        )
        self._diag_button.clicked.connect(self._run_diagnostics)
        btn_row.addWidget(self._diag_button)
        btn_row.addStretch()
        diag_layout.addLayout(btn_row)

        root.addWidget(diag_frame)

        # --- Restart server ---
        restart_frame = QFrame()
        restart_frame.setStyleSheet(
            f"QFrame {{ background: {COLORS['bg_surface']}; "
            f"border: 1px solid {COLORS['border']}; border-radius: 6px; }}"
        )
        restart_layout = QHBoxLayout(restart_frame)
        restart_layout.setContentsMargins(12, 8, 12, 8)

        restart_label = QLabel("Restart ADB server")
        restart_label.setStyleSheet(f"color: {COLORS['text_primary']}; font-size: 12px; {_MONO}")
        restart_layout.addWidget(restart_label)
        restart_layout.addStretch()

        self._restart_button = QPushButton("Restart Server")
        self._restart_button.setStyleSheet(
            f"QPushButton {{ color: {COLORS['accent']}; background: transparent; "
            f"border: 1px solid {COLORS['accent']}; border-radius: 4px; "
            f"padding: 4px 12px; font-size: 12px; {_MONO}}} "
            f"QPushButton:hover {{ background: {COLORS['accent']}22; }}"
        )
        self._restart_button.clicked.connect(self._restart_server)
        restart_layout.addWidget(self._restart_button)

        root.addWidget(restart_frame)

        # --- Connect TCP/IP ---
        tcp_frame = QFrame()
        tcp_frame.setStyleSheet(
            f"QFrame {{ background: {COLORS['bg_surface']}; "
            f"border: 1px solid {COLORS['border']}; border-radius: 6px; }}"
        )
        tcp_layout = QVBoxLayout(tcp_frame)
        tcp_layout.setSpacing(6)
        tcp_layout.setContentsMargins(12, 8, 12, 8)

        tcp_title = QLabel("Connect via TCP/IP")
        tcp_title.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 12px; font-weight: bold; {_MONO}"
        )
        tcp_layout.addWidget(tcp_title)

        tcp_row = QHBoxLayout()
        self._tcp_input = QLineEdit()
        self._tcp_input.setPlaceholderText("192.168.1.100:5555")
        self._tcp_input.setStyleSheet(
            f"color: {COLORS['text_primary']}; background: {COLORS['bg_base']}; "
            f"border: 1px solid {COLORS['border']}; border-radius: 4px; "
            f"padding: 4px 8px; font-size: 12px; {_MONO}"
        )
        tcp_row.addWidget(self._tcp_input, 1)

        self._tcp_button = QPushButton("Connect")
        self._tcp_button.setStyleSheet(
            f"QPushButton {{ color: {COLORS['accent']}; background: transparent; "
            f"border: 1px solid {COLORS['accent']}; border-radius: 4px; "
            f"padding: 4px 12px; font-size: 12px; {_MONO}}} "
            f"QPushButton:hover {{ background: {COLORS['accent']}22; }}"
        )
        self._tcp_button.clicked.connect(self._connect_tcp)
        tcp_row.addWidget(self._tcp_button)
        tcp_layout.addLayout(tcp_row)

        root.addWidget(tcp_frame)

        # --- Pair wireless ---
        pair_frame = QFrame()
        pair_frame.setStyleSheet(
            f"QFrame {{ background: {COLORS['bg_surface']}; "
            f"border: 1px solid {COLORS['border']}; border-radius: 6px; }}"
        )
        pair_layout = QVBoxLayout(pair_frame)
        pair_layout.setSpacing(6)
        pair_layout.setContentsMargins(12, 8, 12, 8)

        pair_title = QLabel("Pair Wireless Device")
        pair_title.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 12px; font-weight: bold; {_MONO}"
        )
        pair_layout.addWidget(pair_title)

        pair_row = QHBoxLayout()
        self._pair_host = QLineEdit()
        self._pair_host.setPlaceholderText("192.168.1.100:37000")
        self._pair_host.setStyleSheet(
            f"color: {COLORS['text_primary']}; background: {COLORS['bg_base']}; "
            f"border: 1px solid {COLORS['border']}; border-radius: 4px; "
            f"padding: 4px 8px; font-size: 12px; {_MONO}"
        )
        pair_row.addWidget(self._pair_host, 1)

        self._pair_code = QLineEdit()
        self._pair_code.setPlaceholderText("Pairing code")
        self._pair_code.setStyleSheet(
            f"color: {COLORS['text_primary']}; background: {COLORS['bg_base']}; "
            f"border: 1px solid {COLORS['border']}; border-radius: 4px; "
            f"padding: 4px 8px; font-size: 12px; {_MONO}"
        )
        pair_row.addWidget(self._pair_code, 1)

        self._pair_button = QPushButton("Pair")
        self._pair_button.setStyleSheet(
            f"QPushButton {{ color: {COLORS['accent']}; background: transparent; "
            f"border: 1px solid {COLORS['accent']}; border-radius: 4px; "
            f"padding: 4px 12px; font-size: 12px; {_MONO}}} "
            f"QPushButton:hover {{ background: {COLORS['accent']}22; }}"
        )
        self._pair_button.clicked.connect(self._pair_device)
        pair_row.addWidget(self._pair_button)
        pair_layout.addLayout(pair_row)

        root.addWidget(pair_frame)

        # --- Status bar ---
        self._status = QLabel("")
        self._status.setWordWrap(True)
        self._status.setStyleSheet(f"color: {COLORS['text_dim']}; font-size: 11px; {_MONO}")
        root.addWidget(self._status)

        # --- Close button ---
        close_row = QHBoxLayout()
        close_row.addStretch()
        close_button = QPushButton("Close")
        close_button.setDefault(True)
        close_button.clicked.connect(self.accept)
        close_row.addWidget(close_button)
        root.addLayout(close_row)

    # ------------------------------------------------------------------
    # Diagnostics
    # ------------------------------------------------------------------

    def _run_diagnostics(self) -> None:
        self._diag_button.setEnabled(False)
        self._diag_button.setText("Checking…")
        self._diag_results.setText("Running diagnostics…")
        self._diag_hint.setText("")
        # Four paths re-run diagnostics (the button, plus the `finally` blocks
        # of connect/restart/pair), so a pass can still be in flight. Rebinding
        # the attribute would drop the last reference to a running QThread,
        # which makes Qt abort the process; stop it first and let the helper
        # retain it if it refuses to stop in time.
        self._detach_diagnostics_worker()
        self._diag_worker = DiagnosticWorker()
        self._diag_worker.finished.connect(self._on_diagnostics_finished)
        self._diag_worker.start()

    def _detach_diagnostics_worker(self) -> None:
        """Stop the current worker so a superseded pass cannot paint results."""
        worker = self._diag_worker
        if worker is None:
            return
        try:
            worker.finished.disconnect(self._on_diagnostics_finished)
        except RuntimeError:
            pass  # never connected, or already disconnected
        # Diagnostics interrupt between checks, so this is normally instant;
        # a worker stuck inside a subprocess is retained by the helper rather
        # than destroyed while running.
        stop_diagnostic_worker(worker, timeout_ms=2000)

    def _on_diagnostics_finished(self, suite: object) -> None:
        from kokertechdfs.adb_diagnostics import DiagnosticSuite

        if not isinstance(suite, DiagnosticSuite):
            self._diag_results.setText("Diagnostics failed to run.")
            self._diag_button.setEnabled(True)
            self._diag_button.setText("Retry")
            return

        lines: list[str] = []
        hints: list[str] = []
        for r in suite.results:
            lines.append(f"{r.icon} {r.label}: {r.message}")
            if not r.ok and r.hint:
                hints.append(f"→ {r.label}:\n  {r.hint}")

        self._diag_results.setText("\n".join(lines))

        if hints:
            self._diag_hint.setText("\n\n".join(hints))
            self._diag_hint.setStyleSheet(f"color: {COLORS['warning']}; font-size: 11px; {_MONO}")
        elif suite.all_ok:
            self._diag_hint.setText("All checks passed.")
            self._diag_hint.setStyleSheet(f"color: {COLORS['success']}; font-size: 11px; {_MONO}")
        else:
            self._diag_hint.setStyleSheet(f"color: {COLORS['warning']}; font-size: 11px; {_MONO}")

        self._diag_button.setEnabled(True)
        self._diag_button.setText("Re-run")

    # ------------------------------------------------------------------
    # ADB operations
    # ------------------------------------------------------------------

    def _restart_server(self) -> None:
        import shutil
        import subprocess

        from PySide6.QtWidgets import QMessageBox

        answer = QMessageBox.question(
            self,
            "Restart ADB Server",
            "Kill and restart the ADB server?\n\n"
            "This will disconnect all currently connected devices.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        adb = shutil.which("adb")
        if not adb:
            self._status.setText("✗ adb binary not found on PATH")
            return

        self._status.setText("Restarting ADB server…")
        self._restart_button.setEnabled(False)
        try:
            subprocess.run(
                [adb, "kill-server"],
                capture_output=True,
                timeout=5,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            import time

            time.sleep(1)
            subprocess.run(
                [adb, "start-server"],
                capture_output=True,
                timeout=10,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            self._status.setText("✓ ADB server restarted")
        except Exception as exc:
            self._status.setText(f"✗ Failed to restart: {exc}")
        finally:
            self._restart_button.setEnabled(True)
            self._run_diagnostics()

    def _connect_tcp(self) -> None:
        import shutil
        import subprocess

        from PySide6.QtWidgets import QMessageBox

        host = self._tcp_input.text().strip()
        if not host:
            self._status.setText("✗ Enter a host:port to connect to")
            return

        answer = QMessageBox.question(
            self,
            "Connect via TCP/IP",
            f"Connect to {host}?\n\nThe device and computer must be on the same network.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        adb = shutil.which("adb")
        if not adb:
            self._status.setText("✗ adb binary not found on PATH")
            return

        self._status.setText(f"Connecting to {host}…")
        self._tcp_button.setEnabled(False)
        try:
            proc = subprocess.run(
                [adb, "connect", host],
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            output = proc.stdout.strip()
            if "connected" in output.lower():
                self._status.setText(f"✓ {output}")
            else:
                self._status.setText(f"✗ {output or proc.stderr.strip()}")
        except Exception as exc:
            self._status.setText(f"✗ Connection failed: {exc}")
        finally:
            self._tcp_button.setEnabled(True)
            self._run_diagnostics()

    def _pair_device(self) -> None:
        import shutil
        import subprocess

        from PySide6.QtWidgets import QMessageBox

        host = self._pair_host.text().strip()
        code = self._pair_code.text().strip()
        if not host or not code:
            self._status.setText("✗ Enter both host:port and pairing code")
            return

        answer = QMessageBox.question(
            self,
            "Pair Wireless Device",
            f"Pair with {host} using the provided code?\n\n"
            "This will authorize the device for ADB debugging.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        adb = shutil.which("adb")
        if not adb:
            self._status.setText("✗ adb binary not found on PATH")
            return

        self._status.setText(f"Pairing with {host}…")
        self._pair_button.setEnabled(False)
        try:
            proc = subprocess.run(
                [adb, "pair", host, code],
                capture_output=True,
                text=True,
                timeout=15,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            output = proc.stdout.strip()
            if "successfully" in output.lower():
                self._status.setText(f"✓ {output}")
                self._pair_host.clear()
                self._pair_code.clear()
            else:
                self._status.setText(f"✗ {output or proc.stderr.strip()}")
        except Exception as exc:
            self._status.setText(f"✗ Pairing failed: {exc}")
        finally:
            self._pair_button.setEnabled(True)
            self._run_diagnostics()

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------

    def closeEvent(self, event: Any) -> None:
        stop_diagnostic_worker(self._diag_worker)
        super().closeEvent(event)
