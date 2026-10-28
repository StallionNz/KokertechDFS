# Implementation Plan: Run cargo with `--locked` so the committed lockfile pins the build

**Track:** the_rust_build_must_use_the_committed_lockfile_20261025
**Source finding:** REL-3 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Bump a dependency in `dfs-core/Cargo.toml` without touching `Cargo.lock` and confirm the current job still passes. — not reproduced in this pass (the phase log says what was proven instead).

## Phase 2: Change

- [x] Add `--locked` to the clippy, test and deny steps. — clippy and test only: `cargo deny` has no `--locked` flag and resolves through the same lockfile.

## Phase 3: Verify

- [ ] The same uncommitted-lock tree now fails with "the lock file needs to be updated but --locked was passed"; restoring the lock passes. — not reproduced in this pass (the phase log says what was proven instead).
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; the workflow itself must parse.

## Risks

- `cargo deny` may not accept `--locked` on its own; pass it to the cargo invocation that wraps the check, or pin the step to `cargo deny --locked` only if supported.

## Phase log (2026-10-28)

Landed in `0227d6f`. `.github/workflows/ci.yml` runs `cargo clippy --workspace
--all-targets --locked` and `cargo test --workspace --locked`.

The refusal itself was reproduced here rather than taken on trust: with the `hex`
`[[package]]` block removed from `Cargo.lock`, `cargo metadata --locked --offline`
exits 101 with "cannot update the lock file … because --locked was passed to
prevent this", and restoring the lock returns 0 (`git diff` clean afterwards).
That is the same flag and the same refusal the two steps now produce. The box
that describes the manifest-bumped shape stays open, because it also asserts the
pre-flag job passed and no pushed run exists here to show it.
