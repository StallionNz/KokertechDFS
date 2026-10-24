# Feature Specification: Fail the bundle build with a named message when the engine is missing

## Overview

`packaging/kokertechdfs.spec:58` executes
`from dfs_headless_cli.main import _LAZY_COMMANDS as _LAZY_CLI_COMMANDS` while the spec
is evaluated, ahead of the docs guard that refuses with an actionable `RuntimeError`.
In a clean checkout where the engine was never installed (`uv sync`/`maturin` not run),
the build dies with a bare `ModuleNotFoundError` traceback from inside the spec instead
of the sentence the file already applies to a missing documentation directory.

## Goals

- A build without the engine installed fails with one sentence naming the cause and
  the fix, not a traceback from a `.spec` file.
- The spec keeps its single source for the lazily registered groups.

## Scope

**In:** the import and its error handling in `packaging/kokertechdfs.spec`, plus the docs-guard pattern it should match.
**Out:** the lazy command table and the docs guard itself.

## Acceptance criteria

- [ ] Building with `dfs` absent from the interpreter raises `RuntimeError` naming `uv sync` and the cargo/`PATH` trap; it raises `ModuleNotFoundError` today.
- [ ] A test in `tests/unit/test_packaging_specs.py` exercises the guard the way it already exercises the docs guard.
- [ ] A normal build with the engine installed is unchanged.
