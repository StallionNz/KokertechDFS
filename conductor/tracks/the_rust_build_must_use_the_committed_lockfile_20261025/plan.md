# Implementation Plan: Run cargo with `--locked` so the committed lockfile pins the build

**Track:** the_rust_build_must_use_the_committed_lockfile_20261025
**Source finding:** REL-3 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Bump a dependency in `dfs-core/Cargo.toml` without touching `Cargo.lock` and confirm the current job still passes.

## Phase 2: Change

- [ ] Add `--locked` to the clippy, test and deny steps.

## Phase 3: Verify

- [ ] The same uncommitted-lock tree now fails with "the lock file needs to be updated but --locked was passed"; restoring the lock passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; the workflow itself must parse.

## Risks

- `cargo deny` may not accept `--locked` on its own; pass it to the cargo invocation that wraps the check, or pin the step to `cargo deny --locked` only if supported.
