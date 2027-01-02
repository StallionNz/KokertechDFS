# Development Workflow for Dfs

## Core Principles

- **The suite is the gate.** A track does not close and no task is marked done
  while `pytest` is red. New behaviour ships with tests that fail first.
- Coverage `>= 80%` across `dfs`, `dfs_headless_cli`, `kokertechdfs`, enforced by
  `--cov-fail-under=80` in CI; the baseline is 82% (2026-10-20).
- Consult [`tool_use_rules.md`](tool_use_rules.md) before issuing tool calls —
  it distils the real failures this project has already hit.
- The repo-root [`AGENTS.md`](../AGENTS.md) is auto-loaded by AI agents at
  session start and links to [`tool_use_rules.md`](tool_use_rules.md).

## Canonical Commands

Run everything through the project virtualenv; do **not** rely on a bare
`python` on `PATH`.

```bash
# Full suite (zero failures since the docs-layout track landed 2026-10-17)
./.venv/Scripts/python.exe -m pytest -q

# Deselect the GUI tests. Every module in tests/gui/ carries a top-level
# `pytestmark = pytest.mark.gui`, so nothing escapes the filter (verified
# 2026-10-20: `pytest tests/gui -m "not gui" --collect-only` collects nothing)
./.venv/Scripts/python.exe -m pytest -m "not gui" -q

# The two formerly-red docs-link files (F-1), kept as a named regression check
./.venv/Scripts/python.exe -m pytest tests/gui/test_launch.py tests/gui/test_onboarding.py -q

# Logging gets dropped when pytest's stdout is redirected to a file; use -v --tb=no
./.venv/Scripts/python.exe -m pytest -v --tb=no -p no:cacheprovider --timeout=120

# Lint / types / security / deps
./.venv/Scripts/python.exe -m ruff check .
./.venv/Scripts/python.exe -m ty check
./.venv/Scripts/python.exe -m bandit -c bandit.yaml -r dfs dfs_headless_cli kokertechdfs
./.venv/Scripts/python.exe -m pip_audit

# Rust
cargo fmt --all --check
cargo clippy --workspace --all-targets -- -D warnings
cargo test --workspace
cargo deny check
```

## Task Implementation Process (TDD)

1. **Understand the requirement** — read the task in
   `conductor/tracks/<track_id>/plan.md` and the finding it cites in
   `SCAN_REPORT_Dfs_20261016.md`.
2. **Plan the change** — identify the smallest seam; prefer editing an existing
   module over adding a new one.
3. **Write the test first** — it must fail for the stated reason before you
   implement. A test that passes before the change proves nothing.
4. **Implement minimally** — do not widen scope beyond the finding.
5. **Verify the fix through the interface the user uses** — for a GUI finding run
   the GUI test, for a CLI finding run the command, for a package change check
   the built artefact. A green unit test is not proof the user-visible behaviour
   changed.
6. **Re-run the affected checks after every subsequent edit** — an earlier pass
   does not cover a later change.
7. **Update the track plan** — mark `- [x] Task: ...` as you go, not in a batch
   at the end.

## Verification Discipline (specific to this repo)

- The four GUI failures this project started with are **green** since the
  docs-layout track landed (2026-10-17). If they go red again the rule still
  holds: do not "fix" them by weakening the assertion or skipping the test —
  fix the missing file the assertion is pointing at.
- When filtering test output through a pipe, preserve the tested command's exit
  status (`set -o pipefail` or capture `$?` explicitly); a successful filter is
  not a passing test.
- A citation checker confirms a line *exists*, not that it says what you claim —
  read the line.
- Never report a check as passing that you did not run (e.g. `cargo test` on a
  machine without the Rust toolchain).

## Conductor User Manual Verification Protocol

When reaching a manual verification checkpoint task:

```markdown
- [ ] Task: Conductor - User Manual Verification '<Phase/Feature Name>' (Protocol in workflow.md)
```

1. Run all automated tests and confirm zero failures.
2. Write the exact commands the user should run and the exact output they should
   expect to see.
3. Prompt the user for verification and wait. Only then mark the task `- [x]`.

## Git Workflow & Changelog Sync

- **Commits are local only.** A repository was restored on 2026-10-20
  (branch `main`, a whole-tree baseline commit) and has **no remote**, so commit
  after each task and never push without being asked.
- Use conventional commit messages: `feat(...)`, `fix(...)`, `test(...)`,
  `docs(...)`, `chore(...)`, `refactor(...)`.
- Record every user-facing change under `## [Unreleased]` in `CHANGELOG.md`
  (`Added` / `Changed` / `Fixed` / `Removed`). The file exists and has since
  2026-10-17; `[Unreleased]` carries every change made since the last release
  (`1.4.2`, 2027-01-03).
- When a track completes and is archived, move `[Unreleased]` entries under a
  `## [x.y.z] - YYYY-MM-DD` heading, bump the version in all four manifests
  (`pyproject.toml`, `dfs-core/Cargo.toml`, `dfs-tui/Cargo.toml`,
  `kokertechdfs/pyproject.toml` — they are consistent at `1.4.2` today), and
  update `conductor/tracks.md`.
- **The four manifests are not the whole version.** `dfs/__init__.py` is what
  `version.py check` and `dfs --version` read; `kokertechdfs/__init__.py`, the
  `ModuleVersion` in `scripts/Dfs.psd1` and `scripts/Dfs.psm1`, the README badge
  and `docs/USER_MANUAL.md` also state it. Bump both `__init__.py` copies, then
  prove the tree is consistent with
  `./.venv/Scripts/python.exe -m dfs.core.version check` (its `sync` maintains
  `dfs/__init__.py` and `dfs-core/Cargo.toml` from `pyproject.toml`, but knows
  nothing of `kokertechdfs/__init__.py`). Refresh `Cargo.lock` and
  `dfs-core/fuzz/Cargo.lock` with `cargo metadata --offline`, and run
  `uv lock --offline`, which updates the `dfs` entry in `uv.lock` — CI syncs
  with `--locked`, so a stale lock fails the build rather than the release.

## Track Ordering Rule

Tracks are executed in the order ranked by the scan report §8.4. A track that
builds on another module's behaviour must not start before the track that fixes
that module's defects; a check that nothing runs is worthless.
