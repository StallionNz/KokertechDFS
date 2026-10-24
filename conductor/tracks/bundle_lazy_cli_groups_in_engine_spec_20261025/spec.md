# Feature Specification: Bundle the lazy CLI groups in the engine-only spec too

## Overview

`packaging/dfs.spec:92` still ends its hidden-import list at `'dfs.dfs_core',` while it
analyses `scripts/freeze_cli_entry.py`, whose command groups are resolved through
`importlib` at first use. The sibling `packaging/kokertechdfs.spec:162` now appends
`*CLI_COMMAND_MODULES` read from `_LAZY_COMMANDS`; the engine-only build kept the
failure, so a `dfs` bundle from that spec raises
`ModuleNotFoundError: No module named 'dfs_headless_cli.report'` the first time a
group is run.

## Goals

- Every group registered in `dfs_headless_cli.main._LAZY_COMMANDS` is present in
  the engine-only bundle and runs from `dist/dfs/`.
- The two specs derive that list from the same registration point, so a new group
  cannot be bundled in one and forgotten in the other.

## Scope

**In:** `packaging/dfs.spec` and any test that pins the spec's hidden imports.
**Out:** the `kokertechdfs` spec (already fixed), the CLI registration table, and
the `dfs.exe` entry point itself.

## Acceptance criteria

- [ ] `pyinstaller packaging/dfs.spec` followed by
      `./dist/dfs/dfs.exe report generate --case-dir <case> --output <tmp>/r.html`
      exits 0; it exits 1 today.
- [ ] The spec's hidden imports are built from `dfs_headless_cli.main._LAZY_COMMANDS`
      rather than a second hard-coded list.
- [ ] A test fails if a module named in that table is missing from either spec.
