# Implementation Plan: Bundle the lazy CLI groups in the engine-only spec too

**Track:** the_engine_bundle_must_load_its_command_groups_20261025
**Source finding:** REL-1 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing spec test named in the finding's `Verify` line and confirm it fails for the stated reason. — not reproduced in this pass (the phase log says what was proven instead).

## Phase 2: Change

- [x] Import `_LAZY_COMMANDS` from `dfs_headless_cli.main` in `dfs.spec` and append `{entry.module for entry in _LAZY_COMMANDS.values()}` to its hidden imports, matching `kokertechdfs.spec`.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; build once and start the frozen `dfs.exe`.

## Risks

- Importing the CLI module at spec-evaluation time makes the build depend on the venv being installed; REL-7 guards that failure with a named message.

## Phase log (2026-10-28)

Landed in `db9ef37`, the same change as `DIFF-1` from diff mode. The engine-only
spec bundles every module in the CLI's lazy table, and
`tests/unit/test_packaging_specs.py::test_both_specs_bundle_the_lazy_cli_groups`
pins both specs.

Verified on 2026-10-28 with the frozen `dist/dfs/dfs.exe`: `extract --help` and
`report generate --help` load the lazily imported groups (exit 0), and
`report generate` on a freshly initialised case exited 0 and wrote its report.
The Phase 1 box stays open: the red state was the original session's, and no
pre-fix binary remains to reproduce it.
