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
