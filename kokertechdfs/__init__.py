"""KokertechDFS -- Kokertech Devices Forensics and Security.

KokertechDFS is a PySide6 desktop GUI that wraps the dfs engine to
provide Android device forensics, security analysis, APK inspection,
network investigation, and case management through a matrix-themed
interface.

Package layout::

    kokertechdfs/
    +-- app.py          # QApplication bootstrap (create_app)
    +-- bridge.py       # GUI <-> engine adapter (load_catalog, make_live_callback)
    +-- launcher.py     # CLI entry point (main)
    +-- case_flow.py    # Case workspace creation adapter
    +-- case_persistence.py  # Active-case save/restore through dfs.toml
    +-- exports.py      # Result export to JSON/HTML/PDF + browser-direct open
    +-- presets.py       # Project presets (Device Forensics, APK Analysis, etc.)
    +-- workers.py      # Per-device async action scheduler
    +-- matrix/         # Digital rain animation widgets
    +-- theme/          # Tokens, QSS builder, font loader
    +-- ui/             # All Qt widgets (main window, module popups, etc.)

The launcher (:mod:`kokertechdfs.launcher`) is the single entry point.
It creates the QApplication, loads the catalog from the engine in a
background thread, and shows the main window within ~200 ms.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

__version__ = "1.2.0"


def _engine_source_roots() -> tuple[Path, ...]:
    """Return candidate source roots that contain the ``dfs`` packages.

    The GUI and engine live in the same repository: the repository root holds
    ``dfs``, ``dfs_headless_cli``, and ``kokertechdfs`` side by side.
    ``DFS_ROOT`` remains an explicit escape hatch for custom installations.
    """
    gui_root = Path(__file__).resolve().parents[1]
    workspace_root = gui_root.parent
    candidates: list[Path] = []
    configured = os.environ.get("DFS_ROOT")
    if configured:
        candidates.append(Path(configured).expanduser())
    candidates.extend(
        (
            gui_root,
            workspace_root / "dfs",
        )
    )

    roots: list[Path] = []
    for candidate in candidates:
        candidate = candidate.resolve()
        if (candidate / "dfs").is_dir() and (candidate / "dfs_headless_cli").is_dir():
            if candidate not in roots:
                roots.append(candidate)
        elif candidate.name == "dfs" and (candidate / "__init__.py").is_file():
            parent = candidate.parent
            if parent not in roots and (parent / "dfs_headless_cli").is_dir():
                roots.append(parent)
    return tuple(roots)


_engine_root: Path | None = None
for _engine_root in reversed(_engine_source_roots()):
    if str(_engine_root) not in sys.path:
        sys.path.insert(0, str(_engine_root))


del _engine_root
