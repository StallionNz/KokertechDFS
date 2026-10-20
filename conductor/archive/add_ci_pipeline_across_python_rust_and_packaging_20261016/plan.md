# Implementation Plan: Add CI pipeline across Python, Rust and packaging

Tracks F-2 and F-7. Ordering note: this track starts only after rank 1 is green,
because a pipeline whose first run is red is a pipeline that gets disabled
(report §8.4 ordering rationale). Rank 1 is green: **1585 tests, 1577 passed, 0 failed**.

## Phase 1: Establish the local baseline — DONE

Every gate was run by hand before being wired, so CI is not pointed at unknown
output. Raw results, reproducible with the commands in `conductor/workflow.md`:

| Gate | Command | Result |
|---|---|---|
| ruff lint | `ruff check .` | **exit 0** (after the fixes below) |
| ruff format | `ruff format --check .` | **exit 0** — 569 files formatted |
| types | `ty check` | **exit 0** — "All checks passed!" |
| bandit (high) | `bandit -c bandit.yaml -r <pkgs> -q --severity-level high` | **exit 0** — 0 high |
| bandit (full) | same, text output | **78 findings: 76 low, 2 medium, 0 high**; 99 sites carry `#nosec` |
| deps | `pip-audit` | **exit 0** after fixing 7 advisories (below) |
| pytest | junitxml, split run | **1585 tests / 1577 passed / 0 failed / 8 skipped** |
| rust fmt | `cargo fmt --all --check` | **exit 0** |
| rust lint | `cargo clippy --workspace --all-targets -- -D warnings` | **exit 0** — clean |
| rust tests | `cargo test --workspace` | **exit 0** — 264 passed (81 dfs-core + 183 dfs-tui) |
| rust deps | `cargo deny check` | **NOT RUN** — `cargo-deny` is not installed on this machine |

Re-measured during verification (2026-10-16), with every gate run by hand again:
`ruff check` exit 0, `ruff format --check` exit 0 (581 files), `ty check` exit 0,
`bandit -q --severity-level high` exit 0, `pip-audit` exit 0 ("No known
vulnerabilities found"), whole-tree `pytest` exit 0 (1644 cases / 1636 passed /
8 skipped), `cargo fmt --all --check` exit 0, `cargo clippy --workspace
--all-targets -- -D warnings` exit 0, `cargo test --workspace` exit 0 (289 tests).
**One number in the table above has moved:** the full bandit report is now **71
findings — 69 low, 2 medium, 0 high** (was 78: 76 low, 2 medium). The seven
disappeared low-severity items are consistent with the `except …: pass` sites
converted or labelled by rank 5; nothing was suppressed to achieve it, and the
enforced gate (high severity, 0 findings) is unaffected.

Structural re-validation of both workflow files: `ci.yml` and `fuzz.yml` parse as
YAML; `ci.yml` has three jobs (`python` with a `3.12/3.13/3.14` matrix, `rust`,
`packaging`), every step has `run` or `uses`, and the matrix names exactly the
declared floor (`requires-python = ">=3.12"`, classifier `Programming Language ::
Python :: 3.12`). Still **not** verified here: `cargo deny check`, `uv build`, and
the 3.12 leg itself — those are what the pipeline's first run settles.

- [x] Task: Record what each configured gate reports
- [x] Task: Decide per gate whether it is enforced or reported (recorded as comments in `.github/workflows/ci.yml`)
- [x] Task: Conductor - User Manual Verification 'Phase 1: Establish the local baseline' (Protocol in workflow.md)

### Two blockers found while taking the baseline

1. **`bandit` and `pip-audit` were not installed at all.** Both are declared in
   `[project.optional-dependencies].dev`; a bare `uv sync` installs
   `[dependency-groups].dev`, which does not contain them (nor `pytest-mock` /
   `pytest-cov`). That split is the *mechanism* behind F-2: the security gates had
   no way to run even if someone tried. The workflow therefore uses
   `uv sync --extra dev` and says why. Installed locally with
   `uv pip install bandit pip-audit` to take the baseline.
2. **`ruff check .` was not clean, for reasons no contributor could fix.** 18 of
   38 findings were inside `.agents/` and `.scratch/` — both already in
   `.gitignore` and neither project source (a vendored audit script and a
   pre-merge backup). Added `extend-exclude = [".agents", ".scratch"]` to
   `[tool.ruff]`. The other 20 were `I001` import-ordering errors introduced by
   *this* track's marker change in `tests/gui/` and were fixed with
   `ruff check --fix` (the project's own tool, not a suppression).

### Dependency advisories fixed (not suppressed)

`pip-audit` reported **7 known vulnerabilities in 2 packages**: `multidict 6.7.1`
(PYSEC-2026-4244) and `pypdf 6.18.0` (six advisories). Fixed by upgrading within
the existing declared constraints, not by silencing the check:

```
uv lock --upgrade-package pypdf --upgrade-package multidict
# multidict 6.7.1 -> 6.9.1 ; pypdf 6.18.0 -> 6.20.1 ; nothing else changed
```

`pip-audit` now reports "No known vulnerabilities found". Verified the upgrade by
running the affected test subsets (`-k "pdf or report or xhtml"` and
`-k "network or aiohttp or threat or intelligence or vt or otx"`) — both exit 0.

## Phase 2: Python job with the version matrix — DONE

- [x] Task: Add `.github/workflows/ci.yml` with `actions/checkout`, `astral-sh/setup-uv`, uv cache, and a Python matrix of 3.12 / 3.13 / 3.14
- [x] Task: Wire `ruff check`, `ruff format --check`, `ty check`, `bandit`, `pip-audit` and `pytest -m "not integration"` into the Python job, with `QT_QPA_PLATFORM=offscreen` and `PYTHONIOENCODING=utf-8` (bandit's text formatter dies with a `charmap` error otherwise)
- [x] Task: Confirm the matrix covers exactly the declared floor, and record the rule that a 3.12 failure lowers the claim rather than dropping the version (F-7)
- [x] Task: Validate the workflow structurally — YAML parses, only legal top-level/job/step keys, all steps have `run` or `uses`, matrix present. Fixed two authoring bugs found this way: an illegal top-level `env_extras:` key and an unquoted colon in a step name.
- [x] Task: Conductor - User Manual Verification 'Phase 2: Python job with the version matrix' (Protocol in workflow.md)

## Phase 3: Rust job — DONE (one gate unverifiable here)

- [x] Task: Add the Rust job: `cargo fmt --all --check`, `cargo clippy --workspace --all-targets -- -D warnings`, `cargo test --workspace`, `cargo deny check`, with a Rust cache
- [x] Task: Verify the commands locally — fmt, clippy and test all exit 0 (evidence in the Phase 1 table)
- [ ] Task: `cargo deny check` — **cannot be verified on this machine** (`cargo-deny` not installed). CI installs it via `taiki-e/install-action`. Flagged as the pipeline's most likely first-run failure, since `deny.toml` has never been executed.

## Phase 4: Packaging job and changelog

- [x] Task: Add a packaging job that runs the docs-guard test, verifies the generated reference is current (`--check`), and builds the wheel and sdist
- [x] Task: Make the docs guard testable in CI by extracting it into `tests/unit/test_packaging_specs.py` (12 tests) instead of leaving it as an ad-hoc shell check
- [x] Task: Record the change under `## [Unreleased]` in `CHANGELOG.md` and update `conductor/tracks.md`
- [x] Task: Conductor - User Manual Verification 'Phase 4: Packaging job and changelog' (Protocol in workflow.md)
  - Verified 2026-10-16 against the hand-run gate set above; the three items CI alone can settle (`cargo deny`, `uv build`, the 3.12 matrix leg) are recorded as unverified rather than assumed.
