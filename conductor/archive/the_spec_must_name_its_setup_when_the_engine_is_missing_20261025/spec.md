# Feature Specification: Name the setup step when the engine is missing

## Overview

`packaging/kokertechdfs.spec:58` runs `from dfs_headless_cli.main import _LAZY_COMMANDS as _LAZY_CLI_COMMANDS` at spec-evaluation time, unguarded. The docs guard a few lines below raises `RuntimeError` naming the command to run; this import instead raises a bare `ModuleNotFoundError` from inside PyInstaller. A maintainer who runs `pyinstaller packaging/kokertechdfs.spec` before `uv sync` therefore gets a traceback that names neither the missing step nor the environment the spec expects.

## Goals

- A missing engine stops the build with one sentence naming the setup command, the same way the documentation guard does.

## Scope

**In:** `packaging/kokertechdfs.spec` and `tests/unit/test_packaging_specs.py`.
**Out:** the engine's own import behaviour.

## Acceptance criteria

- [ ] Without the engine installed, the build prints the setup sentence and exits non-zero.
- [ ] With the engine installed, the build proceeds as before.
- [ ] The guard is exercised by `tests/unit/test_packaging_specs.py` in the same extracted-source style as the docs guard.
