# Implementation Plan: Fail the bundle build with a named message when the engine is missing

**Track:** name_the_missing_engine_in_the_bundle_build_20261025
**Source finding:** DIFF-10 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Run PyInstaller against the spec in an interpreter without `dfs` installed and record the bare `ModuleNotFoundError`. — not reproduced in this pass (the phase log says what was proven instead).

## Phase 2: Fix

- [x] Wrap the `_LAZY_COMMANDS` import in `try/except ImportError` and raise `RuntimeError` naming `uv sync`, `maturin` and the cargo/`PATH` trap, in the shape of the existing docs guard.
- [x] Add the guard to `tests/unit/test_packaging_specs.py`, extracting the block from the spec as that file already does for the docs check.

## Phase 3: Verify

- [x] Re-run the new test and `tests/unit/test_packaging_specs.py`.
- [ ] Rebuild the bundle once to confirm the normal path is unchanged. — not reproduced in this pass (the phase log says what was proven instead).
- [x] Run `ruff check`, `ruff format --check` and `ty check`.

## Risks

- Raising from the spec must not mask a genuine import error inside `dfs_headless_cli.main`; name the module that failed in the message.

## Phase log (2026-10-28)

Landed in `db9ef37` for `packaging/kokertechdfs.spec`, and extended to
`packaging/dfs.spec` on 2026-10-28: that spec started importing the CLI's lazy
table when `DIFF-1` landed, which put the same bare `ModuleNotFoundError` in the
engine-only build. Both specs now raise a `RuntimeError` naming
`pip install -e .` and `maturin develop` instead.

Pinned by the parametrised `test_the_spec_names_the_setup_when_the_engine_is_missing`
and `test_the_spec_guard_passes_with_the_engine_installed` in
`tests/unit/test_packaging_specs.py`, plus
`test_both_specs_name_the_fix_when_the_engine_is_missing`. With `dfs.spec` put
back to its pre-guard text, the first two fail on `[dfs.spec]` — checked by
restoring the committed file and re-running. The two reproduction boxes stay
open: no build was attempted without an engine installed, and the frozen bundle
was not rebuilt after the guard.
