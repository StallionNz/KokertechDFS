# Implementation Plan: Build and start the frozen bundle in CI

**Track:** the_shipped_bundle_must_be_built_and_started_by_the_gate_20261025
**Source finding:** REL-2 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Add the job with `--version` assertions and confirm it fails on the pre-fix spec (the `ModuleNotFoundError` reproduced by hand on 2026-10-25).

## Phase 2: Change

- [ ] Add a Windows packaging job that runs both specs, starts each frozen executable, and uploads the bundle as an artifact.

## Phase 3: Verify

- [ ] Re-run the job on `b63f255`: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; the workflow itself must parse.

## Risks

- A PyInstaller build takes minutes; the job must not be on the critical path of every Python matrix leg, and its cache must not hide a stale bundle.
