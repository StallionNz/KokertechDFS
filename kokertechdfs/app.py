"""QApplication bootstrap for KokertechDFS.

Creates and configures the Qt application with the matrix theme,
bundled fonts, and application metadata.  This is the single entry
point for the GUI process — called by :mod:`kokertechdfs.launcher`.

What it does:

1. Configures ``QT_QPA_FONTDIR`` to point at bundled JetBrains Mono
   TTFs (before PySide6 initializes its runtime).
2. Creates or reuses a :class:`QApplication` instance.
3. Sets application metadata (name, display name, organization).
4. Loads bundled fonts via :func:`~kokertechdfs.theme.fonts.load_fonts`.
5. Applies the matrix theme stylesheet via
   :func:`~kokertechdfs.theme.qss.build_stylesheet`.

High-DPI rounding is set to ``PassThrough`` before the QApplication
is created so fractional scale factors (e.g. 125%, 150%) render
crisply.

Usage::

    from kokertechdfs.app import create_app
    app = create_app()   # or create_app(["--arg1"])
    # ... create MainWindow, etc. ...
    app.exec()
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path


def _configure_qt_fontdir() -> None:
    """Point Qt at bundled fonts before PySide6 initializes its runtime."""
    if os.environ.get("QT_QPA_FONTDIR"):
        return
    if getattr(sys, "frozen", False):
        root = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        font_dir = root / "kokertechdfs" / "resources" / "fonts"
    else:
        font_dir = Path(__file__).parent / "resources" / "fonts"
    if font_dir.is_dir():
        os.environ["QT_QPA_FONTDIR"] = str(font_dir)


_configure_qt_fontdir()

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import QApplication

from kokertechdfs.theme.fonts import load_fonts
from kokertechdfs.theme.qss import build_stylesheet

log = logging.getLogger(__name__)


def icon_path() -> Path:
    """Return the bundled application icon path in source or frozen mode."""
    if getattr(sys, "frozen", False):
        root = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        return root / "kokertechdfs" / "resources" / "icon.ico"
    return Path(__file__).parent / "resources" / "icon.ico"


def create_app(argv: list[str] | None = None) -> QApplication:
    """Create and configure the QApplication.

    Steps:
        1. Create QApplication (or reuse existing)
        2. Load bundled fonts
        3. Apply matrix theme stylesheet
        4. Set application metadata

    Args:
        argv: Command-line arguments (defaults to sys.argv).

    Returns:
        The configured QApplication instance.
    """
    # High-DPI support must be configured before QApplication is created.
    if QGuiApplication.instance() is None:
        QApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )

    # Reuse an existing GUI application.  A QCoreApplication is not
    # sufficient for this bootstrap because the GUI needs widget support.
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        app = QApplication(argv or sys.argv)

    # Application metadata
    app.setApplicationName("KokertechDFS")
    app.setApplicationDisplayName("KokertechDFS")
    app.setOrganizationName("Kokertech")

    # Use the bundled brand icon in source and frozen builds.
    bundled_icon = icon_path()
    if bundled_icon.is_file():
        app.setWindowIcon(QIcon(str(bundled_icon)))
    else:
        log.warning("Bundled application icon not found: %s", bundled_icon)

    # Load fonts (safe to call multiple times)
    active_font = load_fonts()
    log.info("Active font: %s", active_font)

    # Apply theme
    stylesheet = build_stylesheet()
    app.setStyleSheet(stylesheet)

    return app  # type: ignore[return-value]
