# Implementation Plan: Declare the engine as a dependency of the GUI package

**Track:** the_gui_package_must_declare_the_engine_it_imports_20261025
**Source finding:** REL-6 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] In a clean venv, install the GUI package alone and confirm the console script raises `ModuleNotFoundError: No module named 'dfs'`.

## Phase 2: Change

- [x] Add `dfs==<same version>` to the GUI package's dependencies, or declare the package not independently installable and stop publishing its metadata.

## Phase 3: Verify

- [x] Repeat the clean install: `kokertechdfs --version` exits 0.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- Pinning the engine to the same version couples the two releases; the version-sync test must cover the new pin.

## Phase log (2026-10-26)

Landed in `9fb585d` and never ticked. `kokertechdfs/pyproject.toml` declares `dfs>=1.2.0,<2.0` — a hard dependency, with the range keeping a 1.x engine compatible and the version-sync test keeping the two releases together.

Pinned by `tests/unit/test_packaging_specs.py`: `test_the_gui_package_declares_the_engine_it_imports`.

Phase 1 and the clean-install box stay open: no clean venv was created and `kokertechdfs --version` was not run from an installed GUI package.

### Phase 1 and Phase 3 closed (2026-10-28)

The clean install found a worse bug than the missing dependency: **the wheel
contained no `kokertechdfs` package at all.** The first attempt installed the
package into `.venv-gui` with `--no-deps` plus `PySide6>=6.6` (exactly what the
pre-fix metadata declared), and the console script died on
`ModuleNotFoundError: No module named 'kokertechdfs'`. The installed RECORD held
11 lines and zero files under `kokertechdfs/` — just the console-script shim
`kokertechdfs.exe` and the dist-info.

Cause: `kokertechdfs/pyproject.toml` lives *inside* the package it describes, and
`[tool.setuptools.packages.find] include = ["kokertechdfs*"]` searches below the
project root, where no `kokertechdfs` directory exists. Fixed in that manifest by
declaring the layout explicitly:

```toml
[tool.setuptools]
package-dir = { "kokertechdfs" = "." }
packages = ["kokertechdfs", "kokertechdfs.matrix", "kokertechdfs.theme", "kokertechdfs.ui"]

[tool.setuptools.package-data]
kokertechdfs = ["resources/*", "resources/fonts/*"]
```

The explicit list is what keeps the fix honest: a subpackage added later must be a
decision, and `test_the_gui_wheel_ships_every_package_in_the_tree`
(`tests/unit/test_packaging_specs.py`) fails when the list and the tree disagree
(it reads `KeyError: 'package-dir'` against the pre-fix manifest).

Evidence, in `.venv-gui` (Python 3.14) with no engine, no `PYTHONPATH` and the
working directory outside the repository:

```text
$ python -c "import kokertechdfs.exports"
ModuleNotFoundError: No module named 'dfs'          # exports.py:47, REL-6's symptom

$ uv pip install --reinstall --find-links dist ./kokertechdfs
 + dfs==1.2.0                                       # the locally built engine wheel

$ kokertechdfs --version
KokertechDFS 1.2.0                                  # exit 0
$ python -c "import kokertechdfs.exports, kokertechdfs.launcher, dfs.dfs_core"
imports ok                                          # exit 0
$ QT_QPA_PLATFORM=offscreen python -c "from kokertechdfs.app import create_app; create_app([])"
app ok QApplication                                 # exit 0
```

One `uv pip install` of the GUI directory pulled the engine, its dependencies and
the compiled `dfs.dfs_core` extension, so the declared dependency is what makes an
installed GUI work rather than a manual engine install.

`--version` is a weak acceptance criterion and the spec should not lean on it: the
launcher parses `--version` with argparse before any engine import, so it exits 0
even with no engine installed. The check that means something is importing
`kokertechdfs.exports`, which is where `dfs` is imported at module scope.
