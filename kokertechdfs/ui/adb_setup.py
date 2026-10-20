"""Confirmation-gated ADB setup operations for the GUI.

Provides a thin wrapper around the engine's ADB client that requires
an affirmative operator decision before any mutation (restart, connect,
pair).  This prevents accidental server restarts or TCP connections
from background operations.

Key classes:

- :class:`SetupConfirmation` — gates operations behind a callable
that returns True/False (typically a QMessageBox callback).

- :class:`AdbSetupController` — wraps ADB operations (restart server,
start server, connect TCP, switch to TCP/IP, pair wireless) with
confirmation gates.

Usage::

    from kokertechdfs.ui.adb_setup import AdbSetupController

    def confirm(operation: str) -> bool:
        return QMessageBox.question(None, "Confirm", f"{operation}?") == QMessageBox.StandardButton.Yes

    controller = AdbSetupController(adb_client, confirm)
    controller.connect_tcp("192.168.1.100:5555")
"""

from __future__ import annotations

from typing import Any


class SetupConfirmation:
    """Require an affirmative operator decision before an ADB mutation."""

    def __init__(self, confirm: Any) -> None:
        self._confirm = confirm

    def require(self, operation: str) -> None:
        if not self._confirm(operation):
            raise PermissionError(f"ADB setup cancelled: {operation}")


class AdbSetupController:
    """Perform explicit, confirmation-gated ADB setup operations."""

    def __init__(self, adb: Any, confirm: Any) -> None:
        self._adb = adb
        self._gate = SetupConfirmation(confirm)

    def restart_server(self) -> Any:
        self._gate.require("restart ADB server")
        return self._adb.run(["kill-server"])

    def start_server(self) -> Any:
        self._gate.require("start ADB server")
        return self._adb.run(["start-server"])

    def connect_tcp(self, host: str) -> Any:
        self._gate.require(f"connect to {host}")
        return self._adb.connect(host)

    def switch_tcpip(self, serial: str, port: int = 5555) -> Any:
        self._gate.require(f"switch {serial} to TCP/IP on port {port}")
        return self._adb.run(["-s", serial, "tcpip", str(port)])

    def pair_wireless(self, host: str, pairing_code: str) -> Any:
        self._gate.require(f"pair wireless device at {host}")
        return self._adb.run(["pair", host, pairing_code])
