# Feature Specification: Run cargo with `--locked` so the committed lockfile pins the build

## Overview

`.github/workflows/ci.yml:168` runs `cargo clippy --workspace --all-targets -- -D warnings` and `:171` runs `cargo test --workspace` without `--locked`, while `Cargo.lock` is committed at the repository root. A pull request that changes a dependency without regenerating the lock is therefore tested against a graph nobody reviewed, and a clean `cargo build --locked` later fails.

## Goals

- Every cargo step in CI fails when the committed lockfile does not describe the graph it would build.

## Scope

**In:** `.github/workflows/ci.yml` (the rust job's clippy, test and deny steps).
**Out:** the lockfile contents and the maturin build configuration.

## Acceptance criteria

- [ ] The clippy, test and deny steps pass `--locked`.
- [ ] Adding a dependency to `dfs-core/Cargo.toml` without updating the lock makes the rust job fail with the lockfile message.
- [ ] Committing the regenerated lock makes the same job pass again.
