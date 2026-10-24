# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for KokertechDFS frozen distribution.

Builds a onedir distribution containing:
1. KokertechDFS.exe  — Windowed desktop GUI application (PySide6)
2. dfs.exe           — Console CLI and Ratatui TUI engine (Click / crossterm)

Both executables share the same runtime bundle and dependencies in _internal/.

Usage:
    python packaging/clean_dist.py --all
    pyinstaller packaging/kokertechdfs.spec
"""

import importlib.util
import os
import sys

# ---------------------------------------------------------------------------
# Paths (parameterized, not hardcoded)
# ---------------------------------------------------------------------------

# SPECPATH is set by PyInstaller to the directory containing this .spec file.
# Fallback to '.' when running outside PyInstaller (e.g. syntax check).
if 'SPECPATH' not in dir():
    SPECPATH = os.path.abspath('.')
KOKERTECHDFS_DIR = os.path.normpath(os.path.join(SPECPATH, '..'))
_ENGINE_CANDIDATES = [
    KOKERTECHDFS_DIR,
    os.path.join(KOKERTECHDFS_DIR, '..'),
    os.path.normpath(os.path.join(SPECPATH, '..', '..', 'dfs')),
]
ENGINE_DIR = next(
    (c for c in _ENGINE_CANDIDATES if os.path.isdir(os.path.join(c, 'dfs'))),
    _ENGINE_CANDIDATES[-1],
)
ICON_DIR = os.path.join(KOKERTECHDFS_DIR, 'kokertechdfs', 'resources')
ICON_FILES = [
    'icon.ico',
    'icon.png',
    'icon-256.png',
    'icon-transparent.png',
]
FONT_DIR = os.path.join(KOKERTECHDFS_DIR, 'kokertechdfs', 'resources', 'fonts')
TEMPLATE_DIR = os.path.join(ENGINE_DIR, 'dfs', 'templates')
DOCS_DIR = os.path.join(KOKERTECHDFS_DIR, 'docs')

# Ensure the engine is on the Python path so PyInstaller can find dfs.*
sys.path.insert(0, ENGINE_DIR)
sys.path.insert(0, KOKERTECHDFS_DIR)

# The root CLI registers its command groups lazily, importing them through
# ``importlib`` on first use, so static analysis cannot see them: a bundle built
# without them answers ``--help`` and then dies with ModuleNotFoundError on the
# first command it runs (``dfs report generate`` was one). Read the table from
# its single registration point -- ``dfs_headless_cli.main`` -- so a new group is
# bundled without a second list to keep in step.
try:
    from dfs_headless_cli.main import _LAZY_COMMANDS as _LAZY_CLI_COMMANDS
except ImportError as exc:  # pragma: no cover - runs only during a build
    raise RuntimeError(
        "cannot import dfs_headless_cli.main, which the frozen bundle needs: "
        f"{exc}. Build from the project virtualenv with the engine installed: "
        "`./.venv/Scripts/python.exe -m pip install -e .` (that install builds "
        "dfs.dfs_core through maturin), or run `maturin develop` first."
    ) from exc

CLI_COMMAND_MODULES = sorted({entry.module for entry in _LAZY_CLI_COMMANDS.values()})

# The GUI opens these from Help / F1, and the onboarding quickstart links to the
# manual. A build that silently omits them ships a product whose help surfaces
# are dead links, so refuse to build instead of dropping the datas entry.
REQUIRED_DOCS = ['USER_MANUAL.md', 'MODULES_REFERENCE.md']
if not os.path.isdir(DOCS_DIR):
    raise RuntimeError(
        f"documentation directory not found: {DOCS_DIR}. "
        "The frozen build ships the docs the GUI links to; refusing to build without them."
    )
_missing_docs = [
    name for name in REQUIRED_DOCS if not os.path.isfile(os.path.join(DOCS_DIR, name))
]
if _missing_docs:
    raise RuntimeError(
        f"required documentation missing from {DOCS_DIR}: {', '.join(_missing_docs)}. "
        "Regenerate the module reference with scripts/gen_modules_reference.py."
    )

# ---------------------------------------------------------------------------
# Clean previous build output (fresh bundle every run)
# ---------------------------------------------------------------------------

_clean_dist_spec = importlib.util.spec_from_file_location(
    'kokertechdfs_clean_dist',
    os.path.join(SPECPATH, 'clean_dist.py'),
)
_clean_dist_mod = importlib.util.module_from_spec(_clean_dist_spec)
_clean_dist_spec.loader.exec_module(_clean_dist_mod)
_removed = _clean_dist_mod.clean_dist(KOKERTECHDFS_DIR, outputs=('kokertechdfs',))
print('clean-dist: removed ' + ', '.join(str(p) for p in _removed) if _removed else 'clean-dist: nothing to clean')

# ---------------------------------------------------------------------------
# Shared Resources & Hidden Imports
# ---------------------------------------------------------------------------

common_datas = [
    *[
        (os.path.join(ICON_DIR, filename), os.path.join('kokertechdfs', 'resources'))
        for filename in ICON_FILES
        if os.path.isfile(os.path.join(ICON_DIR, filename))
    ],
    *(
        [
            (os.path.join(FONT_DIR, filename), os.path.join('kokertechdfs', 'resources', 'fonts'))
            for filename in os.listdir(FONT_DIR)
            if filename.lower().endswith('.ttf')
        ]
        if os.path.isdir(FONT_DIR)
        else []
    ),
    *(
        [(TEMPLATE_DIR, os.path.join('dfs', 'templates'))]
        if os.path.isdir(TEMPLATE_DIR)
        else []
    ),
    (DOCS_DIR, 'docs'),
]

common_excludes = [
    'matplotlib',
    'numpy',
    'pandas',
    'scipy',
    'PIL',
    'cv2',
]

core_hiddenimports = [
    'dfs',
    'dfs.core',
    'dfs.core.config',
    'dfs.core.console',
    'dfs.core.health',
    'dfs.core.adb',
    'dfs.core.device',
    'dfs.core.logging',
    'dfs.core.exceptions',
    'dfs.core.errors',
    'dfs.core.serialize',
    'dfs.core.case',
    'dfs.core._case_common',
    'dfs.core._case_models',
    'dfs.core._case_artifacts',
    'dfs.core._case_jobs',
    'dfs.core._case_reporting',
    'dfs.core._case_store',
    'dfs.modules',
    'dfs.modules.reporting',
    'dfs.modules.reporting.context',
    'dfs.modules.reporting.html_report',
    'dfs.modules.reporting.pdf_report',
    'dfs.modules.reporting._context_sections',
    'dfs.modules.reporting._evidence_summaries',
    'dfs.modules.security',
    'dfs.modules.security.owasp',
    'dfs_headless_cli',
    'dfs_headless_cli.main',
    'dfs_headless_cli.actions',
    'dfs_headless_cli.actions.registry',
    'dfs_headless_cli.tui_callback',
    'dfs.dfs_core',
    *CLI_COMMAND_MODULES,
]

gui_hiddenimports = core_hiddenimports + [
    'kokertechdfs',
    'kokertechdfs.adb_diagnostics',
    'kokertechdfs.app',
    'kokertechdfs.auth_log',
    'kokertechdfs.bridge',
    'kokertechdfs.case_flow',
    'kokertechdfs.case_persistence',
    'kokertechdfs.launcher',
    'kokertechdfs.exports',
    'kokertechdfs.presets',
    'kokertechdfs.workers',
    'kokertechdfs.theme',
    'kokertechdfs.theme.fonts',
    'kokertechdfs.theme.qss',
    'kokertechdfs.theme.tokens',
    'kokertechdfs.matrix',
    'kokertechdfs.matrix.rain',
    'kokertechdfs.ui',
    'kokertechdfs.ui.adb_setup',
    'kokertechdfs.ui.adb_setup_dialog',
    'kokertechdfs.ui.case_browser',
    'kokertechdfs.ui.case_context_dialog',
    'kokertechdfs.ui.device_panel',
    'kokertechdfs.ui.device_summary',
    'kokertechdfs.ui.diagnostic_worker',
    'kokertechdfs.ui.fade_in_dialog',
    'kokertechdfs.ui.field_widgets',
    'kokertechdfs.ui.main_window',
    'kokertechdfs.ui.module_card',
    'kokertechdfs.ui.module_window',
    'kokertechdfs.ui.export_dialog',
    'kokertechdfs.ui.manifest_viewer',
    'kokertechdfs.ui.onboarding',
    'kokertechdfs.ui.project_picker',
    'kokertechdfs.ui.splash',
    'kokertechdfs.ui.result_view',
    'kokertechdfs.ui.status_bar',
    'PySide6.QtCore',
    'PySide6.QtGui',
    'PySide6.QtWidgets',
]

# ---------------------------------------------------------------------------
# Analysis 1: GUI (KokertechDFS.exe)
# ---------------------------------------------------------------------------

a_gui = Analysis(
    [os.path.join(KOKERTECHDFS_DIR, 'scripts', 'freeze_entry.py')],
    pathex=[ENGINE_DIR, KOKERTECHDFS_DIR],
    binaries=[],
    datas=common_datas,
    hiddenimports=gui_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=common_excludes,
    noarchive=False,
)

pyz_gui = PYZ(a_gui.pure)

exe_gui = EXE(
    pyz_gui,
    a_gui.scripts,
    [],
    exclude_binaries=True,
    name='KokertechDFS',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # Windowed mode
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(KOKERTECHDFS_DIR, 'kokertechdfs', 'resources', 'icon.ico'),
)

# ---------------------------------------------------------------------------
# Analysis 2: Engine CLI / TUI (dfs.exe)
# ---------------------------------------------------------------------------

a_cli = Analysis(
    [os.path.join(KOKERTECHDFS_DIR, 'scripts', 'freeze_cli_entry.py')],
    pathex=[ENGINE_DIR, KOKERTECHDFS_DIR],
    binaries=[],
    datas=common_datas,
    hiddenimports=core_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=common_excludes,
    noarchive=False,
)

pyz_cli = PYZ(a_cli.pure)

exe_cli = EXE(
    pyz_cli,
    a_cli.scripts,
    [],
    exclude_binaries=True,
    name='dfs',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,  # Console mode
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(KOKERTECHDFS_DIR, 'kokertechdfs', 'resources', 'icon.ico'),
)

# ---------------------------------------------------------------------------
# COLLECT: Shared distribution bundle
# ---------------------------------------------------------------------------

coll = COLLECT(
    exe_gui,
    a_gui.binaries,
    a_gui.datas,
    exe_cli,
    a_cli.binaries,
    a_cli.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='kokertechdfs',
)
