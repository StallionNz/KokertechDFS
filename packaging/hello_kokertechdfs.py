"""Minimal windowed app for the PyInstaller spike.

Proves that:
1. PySide6 renders a window in the frozen bundle
2. dfs_core (the Rust .pyd extension) can be imported inside the frozen app
3. The frozen bundle collects all necessary plugins and dependencies

Run standalone:  python packaging/hello_kokertechdfs.py
Build frozen:    pyinstaller packaging/kokertechdfs.spec
"""

from __future__ import annotations

import sys
from pathlib import Path

# --- PySide6 window (must be first Qt import) ---
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QMainWindow,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

APP_NAME = "KokertechDFS"
APP_VERSION = "0.1.0"


class HelloWindow(QMainWindow):
    """Minimal main window proving the frozen bundle works."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION} — PyInstaller Spike")
        self.setMinimumSize(600, 400)

        central = QWidget()
        layout = QVBoxLayout(central)

        # Title
        title = QLabel(f"🔒 {APP_NAME} v{APP_VERSION}")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_font = QFont("Consolas", 18, QFont.Weight.Bold)
        title.setFont(title_font)
        title.setStyleSheet("color: #00FF41; background: #0C0C0C; padding: 20px;")
        layout.addWidget(title)

        # Status log
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setFont(QFont("Consolas", 10))
        self.log.setStyleSheet("color: #D0F0D0; background: #141414;")
        layout.addWidget(self.log)

        self.setCentralWidget(central)
        self.setStyleSheet("background: #0C0C0C;")

        # Run checks
        self._run_checks()

    def _log(self, msg: str) -> None:
        self.log.append(msg)
        # Auto-scroll to bottom
        self.log.moveCursor(QTextCursor.MoveOperation.End)

    def _run_checks(self) -> None:
        self._log("=== PyInstaller Spike — Bundle Verification ===")
        self._log("")

        # Check 1: Python version
        self._log(f"[1] Python: {sys.version}")
        self._log(f"    Executable: {sys.executable}")
        self._log("")

        # Check 2: Frozen status
        frozen = getattr(sys, "frozen", False)
        self._log(f"[2] Frozen: {frozen}")
        if frozen:
            self._log(f"    _MEIPASS: {getattr(sys, '_MEIPASS', 'N/A')}")
        else:
            self._log("    Running from source (not frozen)")
        self._log("")

        # Check 3: Import dfs_core
        self._log("[3] Importing dfs.dfs_core ...")
        try:
            import dfs.dfs_core  # noqa: F401

            version = getattr(dfs.dfs_core, "__version__", "unknown")
            self._log(f"    ✅ dfs.dfs_core imported successfully (version: {version})")
        except ImportError as e:
            self._log(f"    ❌ FAILED: {e}")
        except Exception as e:
            self._log(f"    ⚠️  Import error: {e}")
        self._log("")

        # Check 4: Import dfs core modules
        self._log("[4] Importing dfs.core modules ...")
        try:
            from dfs.core.config import load_config

            self._log(f"    ✅ dfs.core.config.{load_config.__name__} imported")
        except Exception as e:
            self._log(f"    ⚠️  dfs.core.config: {e}")

        try:
            from dfs.core.health import health_status

            self._log(f"    ✅ dfs.core.health.{health_status.__name__} imported")
        except Exception as e:
            self._log(f"    ⚠️  dfs.core.health: {e}")
        self._log("")

        # Check 5: Bundled brand assets
        self._log("[5] Bundled icon assets:")
        resource_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
        icon_dir = resource_root / "kokertechdfs" / "resources"
        icon_files = ("icon.ico", "icon.png", "icon-256.png", "icon-transparent.png")
        for filename in icon_files:
            icon_path = icon_dir / filename
            if icon_path.is_file() and icon_path.stat().st_size > 0:
                self._log(f"    ✅ {filename} ({icon_path.stat().st_size} bytes)")
            else:
                self._log(f"    ❌ MISSING: {filename}")
        self._log("")

        # Check 6: Import PySide6
        self._log("[6] PySide6 version:")
        try:
            import PySide6

            self._log(f"    ✅ PySide6 {PySide6.__version__}")
        except Exception as e:
            self._log(f"    ❌ FAILED: {e}")
        self._log("")

        self._log("=== All checks complete. Close this window to exit. ===")


def main() -> int:
    app = QApplication(sys.argv)
    window = HelloWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
