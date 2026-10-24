# Implementation Plan: Fail the bundle build with a named message when the engine is missing

**Track:** name_the_missing_engine_in_the_bundle_build_20261025
**Source finding:** DIFF-10 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Run PyInstaller against the spec in an interpreter without `dfs` installed and record the bare `ModuleNotFoundError`.

## Phase 2: Fix

- [ ] Wrap the `_LAZY_COMMANDS` import in `try/except ImportError` and raise `RuntimeError` naming `uv sync`, `maturin` and the cargo/`PATH` trap, in the shape of the existing docs guard.
- [ ] Add the guard to `tests/unit/test_packaging_specs.py`, extracting the block from the spec as that file already does for the docs check.

## Phase 3: Verify

- [ ] Re-run the new test and `tests/unit/test_packaging_specs.py`.
- [ ] Rebuild the bundle once to confirm the normal path is unchanged.
- [ ] Run `ruff check`, `ruff format --check` and `ty check`.

## Risks

- Raising from the spec must not mask a genuine import error inside `dfs_headless_cli.main`; name the module that failed in the message.
