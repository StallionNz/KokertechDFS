# Specification: Add CI pipeline across Python, Rust and packaging

**Track type:** `feature` · **Rank 2** · **Findings:** F-2, F-7 (scan report §6, ranked §8.4 #2)

## Overview

The repository configures an unusually complete quality stack and runs none of
it. `ruff`, `ty`, `bandit` and `pip-audit` are configured in `pyproject.toml`;
`bandit.yaml`, `deny.toml`, `clippy.toml` and `rust-toolchain.toml` all exist;
and `ls .github` → *No such file or directory*. There is no workflow file
anywhere in the tree.

That is how the four failures in F-1 were committed and left in the tree. Their
own claim is the strongest evidence: a security tool with no CI cannot show that
its own security checks pass.

Separately (F-7), `requires-python = ">=3.12"` is advertised in `pyproject.toml`,
the classifiers, `abi3-py312` in both crates, `ruff`'s `target-version`, and the
user manual — and the only interpreter ever used is 3.14.0. The declared floor is
unverified.

## Goals

1. Every configured gate runs on every change.
2. The declared Python floor is either **exercised** or **corrected**.
3. The pipeline's first run must be green, so it is not disabled on day one.

## Requirements

- **R1** (F-2): a GitHub Actions workflow with a Python job running, at minimum:
  `ruff check`, `ty check`, `bandit -c bandit.yaml`, `pip-audit`, and `pytest`.
- **R2** (F-7): the Python job runs a **matrix over 3.12, 3.13 and 3.14**, so the
  declared floor is verified rather than assumed. If 3.12 cannot be supported,
  the fix is to lower the claim in `pyproject.toml`, the classifiers and the
  manual — not to drop 3.12 from the matrix silently.
- **R3** (F-2): a Rust job running `cargo fmt --all --check`,
  `cargo clippy --workspace --all-targets -- -D warnings`, `cargo test --workspace`
  and `cargo deny check`.
- **R4** (F-2): the Python-native extension is built before the suite runs, or the
  suite is organised so that a missing `dfs_core` fails loudly rather than
  silently skipping.
- **R5** (F-2): a packaging job that builds the wheel and evaluates the PyInstaller
  specs, so the `DOCS_DIR` guard added by rank 1 is exercised by CI.
- **R6** (F-2): `uv` and `~/.cargo` are cached.
- **R7** (F-2): `integration`-marked tests (which need a live device) are
  deselected in CI; `gui` tests run headless with `QT_QPA_PLATFORM=offscreen`.

## Non-Functional Requirements

- CI must not become a second source of truth for commands: the workflow runs the
  same commands documented in `conductor/workflow.md`.
- No test may be skipped to make CI pass. Environment-dependent tests skip
  themselves under `pytest.mark.integration`.
- No third-party action beyond the officially maintained ones
  (`actions/checkout`, `astral-sh/setup-uv`, `actions/cache`).

## Dependencies

- **Depends on rank 1** (`fix_docs_layout_and_author_the_module_reference`). The
  pipeline's first job must be green; wiring CI while four tests fail produces a
  red badge nobody trusts, which is how gates get removed.
- Nothing depends on this track existing to function, but ranks 3, 7 and 8 are
  only *sustainable* once it does.

## Acceptance Criteria

- [ ] `.github/workflows/ci.yml` exists and is valid YAML.
- [ ] Every command in the workflow passes locally when run by hand, except the
      Rust and packaging jobs where the toolchain is absent — those must be
      reported as "not run" rather than claimed green.
- [ ] `./.venv/Scripts/python.exe -m ruff check .` → exit 0 (or the workflow's
      lint step is scoped to what is fixed in this track, and the narrowed scope
      is stated).
- [ ] `./.venv/Scripts/python.exe -m bandit -c bandit.yaml -r dfs dfs_headless_cli kokertechdfs` → recorded result.
- [ ] `./.venv/Scripts/python.exe -m pip_audit` → recorded result.
- [ ] The Python matrix names exactly the versions in the declared floor claim.
- [ ] `requires-python` and the classifiers agree with what the matrix proves.
- [ ] Changes recorded under `## [Unreleased]` in `CHANGELOG.md`.
