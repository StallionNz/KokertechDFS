# Implementation Plan: Bundle the lazy CLI groups in the engine-only spec too

**Track:** the_engine_bundle_must_load_its_command_groups_20261025
**Source finding:** REL-1 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing spec test named in the finding's `Verify` line and confirm it fails for the stated reason.

## Phase 2: Change

- [ ] Import `_LAZY_COMMANDS` from `dfs_headless_cli.main` in `dfs.spec` and append `{entry.module for entry in _LAZY_COMMANDS.values()}` to its hidden imports, matching `kokertechdfs.spec`.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; build once and start the frozen `dfs.exe`.

## Risks

- Importing the CLI module at spec-evaluation time makes the build depend on the venv being installed; REL-7 guards that failure with a named message.
