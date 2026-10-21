# Implementation Plan: Gates that measure nothing

Findings: F-13, F-14, F-15 (scan `SCAN_REPORT_Dfs_20261020.md` §4).
Ordering: first in the scan's execution order — these gates guard every later
track, and the work is small.

## Phase 1: The artifact check fails closed — DONE

- [x] Task: Write the failing test first in
  `tests/unit/test_footprint_policy.py`: invoking `--check-artifacts` with an
  absent path and with an empty directory must exit non-zero and mention zero
  artifacts. Run it and confirm it fails for that reason (today both exit 0).
- [x] Task: Change the CLI path in `scripts/check_footprint.py` so a run that
  inspected zero artifacts is an error. Keep `artifact_violations()` returning
  `[]` for an empty input — the empty-list contract is correct, the call site is
  what treats "inspected 0" as a pass.
- [x] Task: Verify with
  `python scripts/check_footprint.py --check --check-artifacts /tmp/does-not-exist`
  (expect non-zero and a message naming zero artifacts) and with a directory
  containing a clean wheel (expect exit 0).
- [x] Task: Re-run `pytest tests/unit/test_footprint_policy.py -q` until green.
- [x] Task: Conductor - User Manual Verification 'Phase 1: The artifact check fails closed' (Protocol in workflow.md)

## Phase 2: The gates cover the shipping platform — DONE

- [x] Task: Add `uv run python scripts/check_footprint.py --check --check-artifacts dist/`
  to the `windows` job of `.github/workflows/ci.yml`, immediately after
  "Build wheel and sdist". Verify the workflow still parses with
  `python -c "import yaml,pathlib; yaml.safe_load(pathlib.Path('.github/workflows/ci.yml').read_text())"`
  and that `grep -n "check-artifacts" .github/workflows/ci.yml` shows the step
  under `windows:`.
- [x] Task: Remove `dfs_headless_cli/interactive.py` from
  `[tool.coverage.run].omit` in `pyproject.toml:88`. Measure:
  `pytest -m "not integration" --cov=dfs --cov=dfs_headless_cli --cov=kokertechdfs --cov-report=term --cov-fail-under=80`.
  If the floor fails, add focused tests for the file's action dispatch (menu
  wiring for wallet, credentials, extraction) until it passes; do not restore
  the omission.
- [x] Task: Add `kokertechdfs` to `[tool.ty.src].include` (`pyproject.toml:102`)
  and run `ty check`. Fix the diagnostics it raises, or record each remaining
  one with a reason in `conductor/tech-stack.md`; do not add a blanket ignore.
- [x] Task: Record both gate-scope changes under `## [Unreleased]` in
  `CHANGELOG.md`.
- [x] Task: Verify the full gate set once more:
  `ruff check .`, `ty check`, `pytest -m "not integration" --cov-fail-under=80`.
- [x] Task: Conductor - User Manual Verification 'Phase 2: The gates cover the shipping platform' (Protocol in workflow.md)

## Verification record (2026-10-20)

Measured on this machine, after the formatting pass and again after the
`.coverage` fix below.

| Criterion | Command | Result |
|---|---|---|
| R1/R2, absent path | `python scripts/check_footprint.py --check --check-artifacts <absent>` | exit **2**, stderr `… inspected 0 artifacts - ['…\\nope'] is absent or empty …` |
| R1/R2, absent path without `--check` | same, no `--check` | exit **2** — the zero-input case is an invocation error, so no flag can turn it into a pass |
| R1/R2, empty directory | `--check-artifacts <empty dir>` | exit **2** (pinned in the test) |
| R1/R2, clean wheel | `--check --check-artifacts <clean .whl>` | exit **0**, `No local-only content inside the inspected artifacts.` |
| R2, pinned | `pytest tests/unit/test_footprint_policy.py -q` | 7 passed |
| R3 | `grep -n check-artifacts .github/workflows/ci.yml` | `:209` under `windows:`, directly after `uv build`; still present at `:278` in `packaging:`; workflow parses |
| R4 | `pytest -m "not integration" --cov=… --cov-fail-under=80` | exit **0**, total **81.85%**; `coverage report --include=dfs_headless_cli/interactive.py` lists it at 251 statements / 15% |
| R5 | `ty check` | exit **0**, 50 diagnostics fixed (none suppressed), `kokertechdfs` in `[tool.ty.src].include` |
| Full gate set | `ruff check .`, `ruff format --check .`, `ty check` | exit **0** each |

### Deviation 1 — exit code 2, not 1

The plan said "non-zero"; the zero-input case now exits **2** and prints to
stderr, matching how the script already treats a broken invocation, and it does
so with or without `--check`. Without this, `--check-artifacts dist/` on its own
(exactly how a developer runs it) still printed a warning and exited 0.

### Deviation 2 — the gate counted a coverage database as shipped source

Running `pytest --cov` leaves `.coverage` (~2.1 MiB) at the repository root.
`source_files()` excluded local-only trees and suffixes but not local *files*
with no suffix, so the database was measured as shipped source and tripped the
1 MiB per-file rule: `pytest tests/unit/test_footprint_policy.py` went red after
any coverage run, and `--check-artifacts` on a clean wheel returned 1 for a
reason that had nothing to do with the wheel. `.coverage`, its parallel-mode
shards and `coverage.xml` are now local-only by name, `.coverage` is added to
the must-stay-in-`.gitignore` list, and the test asserts both directions
(`.coverage*` excluded, `.gitattributes` still shipped). Tree re-measured at
**8.7 MiB in 840 files**.

### What this track deliberately did not do

- `packaging/*.spec` is still never built in CI — F-14 records it and the spec
  puts it out of scope for this track.
- All 50 `ty` diagnostics were fixed rather than recorded as exceptions, so no
  entry in `conductor/tech-stack.md` was needed. Two of them were real bugs
  (`make_app_context(config_path=...)` reading `.config` off a bare `DfsConfig`;
  `ExportFormatDialog.result()` overriding `QDialog.result() -> int` with a
  tuple, renamed to `selection()`).
- CI has still never run: the repository has no remote, so every result above is
  a hand-run of the same command the workflow calls.
