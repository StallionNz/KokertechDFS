# Feature Specification: Build and start the frozen bundle in CI

## Overview

`.github/workflows/ci.yml:42` declares exactly `python`, `rust`, `windows` and `packaging`; none runs `pyinstaller packaging/*.spec`, and the `uv build` steps produce only a wheel and sdist. `tests/unit/test_packaging_specs.py:24` checks the specs' docs guard, not that a frozen entry point runs. The `ModuleNotFoundError` that shipped in the rebuilt bundle was found by running it by hand while CI reported the same commit green.

## Goals

- The artifact the project ships is built and started by a gate, so a missing module or a broken entry point fails CI rather than the operator.

## Scope

**In:** `.github/workflows/ci.yml` (a Windows packaging job), `packaging/dfs.spec` (its own build), and the build's uploaded artifact.
**Out:** code signing and release publication, which REL-4 owns.

## Acceptance criteria

- [ ] The new job runs both specs and asserts `dist/kokertechdfs/dfs.exe --version` and `dist/dfs/dfs.exe --version` exit 0.
- [ ] A frozen GUI import smoke runs offscreen so the windowed executable is started, not only linked.
- [ ] The job fails on `cfc9e38~1` (the pre-fix spec) and passes on `b63f255`.
