# Implementation Plan: Gates that measure nothing

Findings: F-13, F-14, F-15 (scan `SCAN_REPORT_Dfs_20261020.md` §4).
Ordering: first in the scan's execution order — these gates guard every later
track, and the work is small.

## Phase 1: The artifact check fails closed

- [ ] Task: Write the failing test first in
  `tests/unit/test_footprint_policy.py`: invoking `--check-artifacts` with an
  absent path and with an empty directory must exit non-zero and mention zero
  artifacts. Run it and confirm it fails for that reason (today both exit 0).
- [ ] Task: Change the CLI path in `scripts/check_footprint.py` so a run that
  inspected zero artifacts is an error. Keep `artifact_violations()` returning
  `[]` for an empty input — the empty-list contract is correct, the call site is
  what treats "inspected 0" as a pass.
- [ ] Task: Verify with
  `python scripts/check_footprint.py --check --check-artifacts /tmp/does-not-exist`
  (expect non-zero and a message naming zero artifacts) and with a directory
  containing a clean wheel (expect exit 0).
- [ ] Task: Re-run `pytest tests/unit/test_footprint_policy.py -q` until green.
- [ ] Task: Conductor - User Manual Verification 'Phase 1: The artifact check fails closed' (Protocol in workflow.md)

## Phase 2: The gates cover the shipping platform

- [ ] Task: Add `uv run python scripts/check_footprint.py --check --check-artifacts dist/`
  to the `windows` job of `.github/workflows/ci.yml`, immediately after
  "Build wheel and sdist". Verify the workflow still parses with
  `python -c "import yaml,pathlib; yaml.safe_load(pathlib.Path('.github/workflows/ci.yml').read_text())"`
  and that `grep -n "check-artifacts" .github/workflows/ci.yml` shows the step
  under `windows:`.
- [ ] Task: Remove `dfs_headless_cli/interactive.py` from
  `[tool.coverage.run].omit` in `pyproject.toml:88`. Measure:
  `pytest -m "not integration" --cov=dfs --cov=dfs_headless_cli --cov=kokertechdfs --cov-report=term --cov-fail-under=80`.
  If the floor fails, add focused tests for the file's action dispatch (menu
  wiring for wallet, credentials, extraction) until it passes; do not restore
  the omission.
- [ ] Task: Add `kokertechdfs` to `[tool.ty.src].include` (`pyproject.toml:102`)
  and run `ty check`. Fix the diagnostics it raises, or record each remaining
  one with a reason in `conductor/tech-stack.md`; do not add a blanket ignore.
- [ ] Task: Record both gate-scope changes under `## [Unreleased]` in
  `CHANGELOG.md`.
- [ ] Task: Verify the full gate set once more:
  `ruff check .`, `ty check`, `pytest -m "not integration" --cov-fail-under=80`.
- [ ] Task: Conductor - User Manual Verification 'Phase 2: The gates cover the shipping platform' (Protocol in workflow.md)
