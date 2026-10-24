# Implementation Plan: Bundle the lazy CLI groups in the engine-only spec too

**Track:** bundle_lazy_cli_groups_in_engine_spec_20261025
**Source finding:** DIFF-1 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Build `packaging/dfs.spec` and run `dist/dfs/dfs.exe report generate --case-dir <case> --output <tmp>/r.html`; record the `ModuleNotFoundError` it prints today.

## Phase 2: Fix

- [ ] In `packaging/dfs.spec`, import `_LAZY_COMMANDS` from `dfs_headless_cli.main` after the engine path is on `sys.path`, and append `*CLI_COMMAND_MODULES` to `core_hiddenimports`, mirroring `packaging/kokertechdfs.spec:162`.
- [ ] Add a guard test that both specs' hidden imports cover every module in `_LAZY_COMMANDS`, so the next group cannot be bundled in one spec only.

## Phase 3: Verify

- [ ] Rebuild and re-run the command: it exits 0.
- [ ] Re-run the new guard test, then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- Importing `dfs_headless_cli.main` at spec evaluation pulls in `click` and `dfs.branding`; a build machine without the engine installed now fails with an import error, which DIFF-10 addresses for the sibling spec.
