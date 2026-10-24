# Implementation Plan: Name the setup step when the engine is missing

**Track:** the_spec_must_name_its_setup_when_the_engine_is_missing_20261025
**Source finding:** REL-7 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Extract the import block in a test and assert it raises `RuntimeError` mentioning the setup command when `dfs_headless_cli` is absent; confirm it fails today.

## Phase 2: Change

- [ ] Wrap the import in `try/except ImportError` and raise `RuntimeError` naming the environment setup command, matching the docs guard's pattern.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; build once with the engine installed.

## Risks

- The spec is evaluated by PyInstaller, not Python directly; the guard must not depend on `__main__` or on a working directory.
