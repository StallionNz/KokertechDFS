# Implementation Plan: Declare the engine as a dependency of the GUI package

**Track:** the_gui_package_must_declare_the_engine_it_imports_20261025
**Source finding:** REL-6 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] In a clean venv, install the GUI package alone and confirm the console script raises `ModuleNotFoundError: No module named 'dfs'`.

## Phase 2: Change

- [x] Add `dfs==<same version>` to the GUI package's dependencies, or declare the package not independently installable and stop publishing its metadata.

## Phase 3: Verify

- [ ] Repeat the clean install: `kokertechdfs --version` exits 0.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- Pinning the engine to the same version couples the two releases; the version-sync test must cover the new pin.

## Phase log (2026-10-26)

Landed in `9fb585d` and never ticked. `kokertechdfs/pyproject.toml` declares `dfs>=1.2.0,<2.0` — a hard dependency, with the range keeping a 1.x engine compatible and the version-sync test keeping the two releases together.

Pinned by `tests/unit/test_packaging_specs.py`: `test_the_gui_package_declares_the_engine_it_imports`.

Phase 1 and the clean-install box stay open: no clean venv was created and `kokertechdfs --version` was not run from an installed GUI package.
