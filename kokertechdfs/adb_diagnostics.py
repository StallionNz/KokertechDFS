"""ADB driver and connectivity diagnostics.

Provides a lightweight diagnostic suite that checks whether ADB is
installed, the server is reachable, drivers are bound, and at least
one device is detected.  Used by the first-run onboarding dialog to
surface actionable guidance before the operator tries to use the tool.

Usage::

    from kokertechdfs.adb_diagnostics import run_diagnostics

    results = run_diagnostics()
    for r in results:
        print(f"{r.icon} {r.label}: {r.message}")
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _noop() -> bool:
    """Default no-op interrupt check — always returns False."""
    return False


# ---------------------------------------------------------------------------
# Result model
# ---------------------------------------------------------------------------


@dataclass
class DiagnosticResult:
    """One diagnostic check outcome."""

    label: str
    ok: bool
    message: str
    hint: str = ""
    icon: str = "✓"

    def __post_init__(self) -> None:
        if not self.ok:
            self.icon = "✗"


@dataclass
class DiagnosticSuite:
    """Ordered collection of diagnostic results."""

    results: list[DiagnosticResult] = field(default_factory=list)

    @property
    def all_ok(self) -> bool:
        return all(r.ok for r in self.results)

    @property
    def error_count(self) -> int:
        return sum(1 for r in self.results if not r.ok)


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------


def _check_adb_binary(*, interrupted: Callable[[], bool] = _noop) -> DiagnosticResult:
    """Check if the ``adb`` binary is on PATH."""
    if interrupted():
        return DiagnosticResult(label="ADB binary", ok=False, message="Interrupted")
    adb = shutil.which("adb")
    if adb is None:
        return DiagnosticResult(
            label="ADB binary",
            ok=False,
            message="adb not found on PATH",
            hint=(
                "Download Android platform-tools from "
                "https://developer.android.com/tools/releases/platform-tools "
                "and add the folder to your PATH."
            ),
        )
    # Check version
    try:
        proc = subprocess.run(
            [adb, "version"],
            capture_output=True,
            text=True,
            timeout=3,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        version_line = proc.stdout.strip().split("\n")[0] if proc.stdout else "unknown"
        return DiagnosticResult(
            label="ADB binary",
            ok=True,
            message=f"Found: {adb} ({version_line})",
        )
    except Exception as exc:
        return DiagnosticResult(
            label="ADB binary",
            ok=False,
            message=f"adb found but failed to run: {exc}",
            hint="Re-download platform-tools and ensure adb.exe is not corrupted.",
        )


def _check_adb_server(*, interrupted: Callable[[], bool] = _noop) -> DiagnosticResult:
    """Check if the ADB server is running and reachable."""
    if interrupted():
        return DiagnosticResult(label="ADB server", ok=False, message="Interrupted")
    adb = shutil.which("adb")
    if adb is None:
        return DiagnosticResult(
            label="ADB server",
            ok=False,
            message="Cannot check — adb binary not found",
            hint="Install platform-tools first.",
        )
    try:
        # Try to get server version (works even if server isn't running —
        # it starts the server automatically).
        proc = subprocess.run(
            [adb, "start-server"],
            capture_output=True,
            text=True,
            timeout=3,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if proc.returncode == 0:
            return DiagnosticResult(
                label="ADB server",
                ok=True,
                message="ADB server is running",
            )
        return DiagnosticResult(
            label="ADB server",
            ok=False,
            message=f"ADB server failed to start: {proc.stderr.strip() or proc.stdout.strip()}",
            hint="Try running 'adb kill-server' then 'adb start-server' manually.",
        )
    except subprocess.TimeoutExpired:
        return DiagnosticResult(
            label="ADB server",
            ok=False,
            message="ADB server start timed out",
            hint="Another process may be holding port 5037. Close other ADB instances.",
        )
    except Exception as exc:
        return DiagnosticResult(
            label="ADB server",
            ok=False,
            message=f"Failed to start ADB server: {exc}",
        )


def _check_devices(*, interrupted: Callable[[], bool] = _noop) -> DiagnosticResult:
    """Check if any devices are detected via ``adb devices``."""
    if interrupted():
        return DiagnosticResult(label="Device detection", ok=False, message="Interrupted")
    adb = shutil.which("adb")
    if adb is None:
        return DiagnosticResult(
            label="Device detection",
            ok=False,
            message="Cannot check — adb binary not found",
        )
    try:
        proc = subprocess.run(
            [adb, "devices"],
            capture_output=True,
            text=True,
            timeout=3,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        lines = [
            line
            for line in proc.stdout.strip().split("\n")[1:]
            if line.strip() and "List of" not in line
        ]
        devices = []
        unauthorized = []
        for line in lines:
            parts = line.split("\t")
            if len(parts) >= 2:
                serial, state = parts[0].strip(), parts[1].strip()
                if state == "device":
                    devices.append(serial)
                elif state == "unauthorized":
                    unauthorized.append(serial)

        if devices:
            return DiagnosticResult(
                label="Device detection",
                ok=True,
                message=f"{len(devices)} device(s) connected: {', '.join(devices)}",
            )
        if unauthorized:
            return DiagnosticResult(
                label="Device detection",
                ok=False,
                message=f"{len(unauthorized)} device(s) detected but unauthorized",
                hint="Check the phone screen for an 'Allow USB debugging?' prompt and tap Allow.",
            )
        return DiagnosticResult(
            label="Device detection",
            ok=False,
            message="No devices detected",
            hint=(
                "1. Enable Developer Options (tap Build Number 7 times)\n"
                "2. Enable USB Debugging in Developer Options\n"
                "3. Plug in the USB cable and accept the RSA prompt\n"
                "4. Check Device Manager for yellow warning icons"
            ),
        )
    except Exception as exc:
        return DiagnosticResult(
            label="Device detection",
            ok=False,
            message=f"Failed to check devices: {exc}",
        )


def _check_driver_visibility(*, interrupted: Callable[[], bool] = _noop) -> DiagnosticResult:
    """Check Windows Device Manager for ADB-related driver issues.

    This is a best-effort check using PowerShell — it only works on
    Windows and requires no elevation (reads from PnP device tree).
    """
    if interrupted():
        return DiagnosticResult(label="USB drivers", ok=False, message="Interrupted")
    if sys.platform != "win32":
        return DiagnosticResult(
            label="USB drivers",
            ok=True,
            message="Driver check skipped (not Windows)",
        )
    try:
        proc = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                (
                    "Get-PnpDevice | "
                    "Where-Object { $_.Status -eq 'Unknown' -and "
                    "$_.InstanceId -match 'VID_.*PID_.*' } | "
                    "Measure-Object | Select-Object -ExpandProperty Count"
                ),
            ],
            capture_output=True,
            text=True,
            timeout=3,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        count_str = proc.stdout.strip()
        count = int(count_str) if count_str.isdigit() else 0

        if count == 0:
            return DiagnosticResult(
                label="USB drivers",
                ok=True,
                message="No unrecognized USB devices in Device Manager",
            )

        return DiagnosticResult(
            label="USB drivers",
            ok=False,
            message=f"{count} unrecognized USB device(s) in Device Manager",
            hint=(
                "Open Device Manager and look for devices with yellow warning icons.\n"
                "Right-click → Update Driver → Browse my computer → point to the\n"
                "Universal ADB Driver folder (C:\\Program Files (x86)\\ClockworkMod\\\n"
                "Universal Adb Driver\\usb_driver) or your manufacturer's USB driver."
            ),
        )
    except Exception:
        return DiagnosticResult(
            label="USB drivers",
            ok=True,
            message="Driver check skipped (PowerShell unavailable)",
        )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def run_diagnostics(*, interrupted: Callable[[], bool] = _noop) -> DiagnosticSuite:
    """Run all ADB diagnostics and return a :class:`DiagnosticSuite`.

    Checks are ordered from foundational (binary) to specific (devices).
    Each check is independent — a failure in an earlier check doesn't
    prevent later checks from running.

    *interrupted* is called before each check; if it returns ``True``
    the remaining checks are skipped and their results show as
    "Interrupted".  This lets a QThread stop cleanly on close.
    """
    suite = DiagnosticSuite()
    suite.results.append(_check_adb_binary(interrupted=interrupted))
    suite.results.append(_check_adb_server(interrupted=interrupted))
    suite.results.append(_check_devices(interrupted=interrupted))
    suite.results.append(_check_driver_visibility(interrupted=interrupted))
    return suite
