# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for standalone dfs engine CLI/TUI executable.

Builds dfs.exe directly into dist/dfs/.

Usage:
    pyinstaller packaging/dfs.spec
"""

import os
import sys

if 'SPECPATH' not in dir():
    SPECPATH = os.path.abspath('.')
KOKERTECHDFS_DIR = os.path.normpath(os.path.join(SPECPATH, '..'))
ENGINE_DIR = KOKERTECHDFS_DIR
TEMPLATE_DIR = os.path.join(ENGINE_DIR, 'dfs', 'templates')
DOCS_DIR = os.path.join(KOKERTECHDFS_DIR, 'docs')

sys.path.insert(0, ENGINE_DIR)
sys.path.insert(0, KOKERTECHDFS_DIR)

# The root CLI registers its command groups lazily, importing them through
# ``importlib`` on first use, so static analysis cannot see them: a bundle built
# without them answers ``--help`` and then dies with ModuleNotFoundError on the
# first command it runs (``dfs report generate`` was one). Read the table from
# its single registration point -- ``dfs_headless_cli.main`` -- so a new group is
# bundled without a second list to keep in step. The sibling spec in this
# directory gained the same block; both analyse ``scripts/freeze_cli_entry.py``.
#
# The import runs while this spec is evaluated, so without an engine installed
# PyInstaller died on a bare ModuleNotFoundError from inside the spec -- naming
# neither the missing step nor the environment the build expects. Say what to
# do instead; the sibling spec's guard is the same block.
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

common_datas = [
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

a = Analysis(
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

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='dfs',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(KOKERTECHDFS_DIR, 'kokertechdfs', 'resources', 'icon.ico'),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='dfs',
)
