"""Pytest bootstrap for headless, non-flashing Qt tests."""

from __future__ import annotations

import os

# Must be set before any test imports PySide6 or creates QApplication.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


import pytest
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="session")
def qapp():
    """Return the single headless Qt application used by GUI tests."""
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        app = QApplication([])
    return app


def pytest_terminal_summary(terminalreporter) -> None:
    """Surface failures as GitHub annotations (log download needs admin)."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    for kind in ("failed", "error"):
        for report in terminalreporter.stats.get(kind, []):
            nodeid = getattr(report, "nodeid", "unknown")
            detail = ""
            longrepr = getattr(report, "longrepr", None)
            if longrepr is not None:
                lines = [line for line in str(longrepr).splitlines() if line.strip()]
                if lines:
                    detail = f" -- {lines[-1][:300]}"
            message = f"{nodeid}{detail}"
            # Workflow-command escaping: % first, then CR/LF.
            message = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
            print(f"::error title=pytest {kind}::{message}")
