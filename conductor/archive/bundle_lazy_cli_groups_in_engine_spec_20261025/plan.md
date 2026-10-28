# Implementation Plan: Bundle the lazy CLI groups in the engine-only spec too

**Track:** bundle_lazy_cli_groups_in_engine_spec_20261025
**Source finding:** DIFF-1 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Build `packaging/dfs.spec` and run `dist/dfs/dfs.exe report generate --case-dir <case> --output <tmp>/r.html`; record the `ModuleNotFoundError` it prints today. — not reproduced in this pass (the phase log says what was proven instead).

## Phase 2: Fix

- [x] In `packaging/dfs.spec`, import `_LAZY_COMMANDS` from `dfs_headless_cli.main` after the engine path is on `sys.path`, and append `*CLI_COMMAND_MODULES` to `core_hiddenimports`, mirroring `packaging/kokertechdfs.spec:162`.
- [x] Add a guard test that both specs' hidden imports cover every module in `_LAZY_COMMANDS`, so the next group cannot be bundled in one spec only.

## Phase 3: Verify

- [x] Rebuild and re-run the command: it exits 0.
- [x] Re-run the new guard test, then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- Importing `dfs_headless_cli.main` at spec evaluation pulls in `click` and `dfs.branding`; a build machine without the engine installed now fails with an import error, which DIFF-10 addresses for the sibling spec.

## Phase log (2026-10-28)

Landed in `db9ef37` and never ticked. `packaging/dfs.spec` imports `_LAZY_COMMANDS`
from `dfs_headless_cli.main` and appends `CLI_COMMAND_MODULES` to its hidden imports,
and `tests/unit/test_packaging_specs.py::test_both_specs_bundle_the_lazy_cli_groups`
requires the block in both specs.

Proven on the real frozen engine-only bundle (`dist/dfs/dfs.exe`, rebuilt from this
spec on 2026-10-28): `case init` exited 0 and `report generate --case-dir …
--output …` exited 0 and wrote the HTML — the command whose `ModuleNotFoundError`
the finding recorded. The Phase 1 box stays open because the pre-fix binary no
longer exists here to print that traceback; the reproduction is the audit's, not
this pass's.
