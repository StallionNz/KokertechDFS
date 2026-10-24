# Implementation Plan: Declare the engine as a dependency of the GUI package

**Track:** the_gui_package_must_declare_the_engine_it_imports_20261025
**Source finding:** REL-6 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] In a clean venv, install the GUI package alone and confirm the console script raises `ModuleNotFoundError: No module named 'dfs'`.

## Phase 2: Change

- [ ] Add `dfs==<same version>` to the GUI package's dependencies, or declare the package not independently installable and stop publishing its metadata.

## Phase 3: Verify

- [ ] Repeat the clean install: `kokertechdfs --version` exits 0.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- Pinning the engine to the same version couples the two releases; the version-sync test must cover the new pin.
