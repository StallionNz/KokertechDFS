# Feature Specification: Bundle the lazy CLI groups in the engine-only spec too

## Overview

`packaging/dfs.spec:92` ends its hidden-import list at `'dfs.dfs_core',` with no CLI command modules, while the root group resolves every subcommand through `getattr(importlib.import_module(entry.module), entry.attribute)` at `dfs_headless_cli/main.py:140`. `packaging/kokertechdfs.spec:58` was fixed on 2026-10-25 by importing `_LAZY_COMMANDS` and appending all 20 modules; the engine-only spec still carries the pre-fix list. A build from `dfs.spec` answers `--version` and `--help`, then fails `dfs report generate` with `ModuleNotFoundError: No module named 'dfs_headless_cli.report'`.

## Goals

- Both specs take the command list from the one registration point, so no lazily imported group can be missing from either bundle.

## Scope

**In:** `packaging/dfs.spec` and `tests/unit/test_packaging_specs.py`.
**Out:** the CLI's lazy registration itself and the GUI spec, which is already fixed.

## Acceptance criteria

- [ ] `tests/unit/test_packaging_specs.py` asserts `dfs.spec` covers every module in `_LAZY_COMMANDS`.
- [ ] `pyinstaller packaging/dfs.spec` followed by `dist/dfs/dfs.exe report generate --help` exits 0.
- [ ] A group added to `_LAZY_COMMANDS` later needs no second list.
