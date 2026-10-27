# Implementation Plan: Name the setup step when the engine is missing

**Track:** the_spec_must_name_its_setup_when_the_engine_is_missing_20261025
**Source finding:** REL-7 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Extract the import block in a test and assert it raises `RuntimeError` mentioning the setup command when `dfs_headless_cli` is absent; confirm it fails today.

## Phase 2: Change

- [x] Wrap the import in `try/except ImportError` and raise `RuntimeError` naming the environment setup command, matching the docs guard's pattern.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; build once with the engine installed.

## Risks

- The spec is evaluated by PyInstaller, not Python directly; the guard must not depend on `__main__` or on a working directory.

### Closed (2026-10-28)

The guard had landed in `packaging/kokertechdfs.spec` beside the docs guard, and
`test_the_gui_spec_names_the_fix_when_the_engine_is_missing` only checked that its
words were present — a string test cannot show that the guard is reached, nor that
it is reached *first*.

Two tests now execute the block as written in the spec
(`_extract_engine_guard()` extracts it verbatim, the pattern the docs guard
already uses):

- `test_the_spec_names_the_setup_when_the_engine_is_missing` replaces
  `builtins.__import__` with one that refuses `dfs_headless_cli` and asserts the
  `RuntimeError` names the module, the underlying `ImportError` text,
  `pip install -e .` and `maturin develop`.
- `test_the_spec_guard_passes_with_the_engine_installed` executes the same block
  unmodified and asserts the table it produces is non-empty, so the repair
  sentence cannot swallow the build's command table.

Red state, with the spec's `try/except` replaced by the bare import it had before:

```text
AssertionError: the spec has no engine-import guard
assert 'try:
    from dfs_headless_cli.main import _LAZY_COMMANDS' in '# -*- mode: python ...'
```

Green with the spec restored: 2 passed, 24 passed across
`test_packaging_specs.py` + `test_version_sync.py`, `ruff check`,
`ruff format --check` and `ty check` clean.

Build with the engine installed:
`./.venv/Scripts/python.exe -m PyInstaller packaging/kokertechdfs.spec --noconfirm
--log-level WARN` exits 0 and writes `dist/kokertechdfs` (346 MB). The two
`pycparser` hidden-import warnings are pre-existing and unrelated.
