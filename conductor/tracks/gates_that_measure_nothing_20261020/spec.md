# Specification: Gates that measure nothing

## Overview

Three of the repository's quality gates can be green while examining nothing,
which is worse than a missing gate because the checkmark is real. The artifact
check exits 0 when its path does not exist (`scripts/check_footprint.py:253`);
the Windows job — the only place a Windows wheel exists — never runs that check
(`.github/workflows/ci.yml:204`); and both the coverage floor and the type gate
are scoped narrower than the product, omitting `dfs_headless_cli/interactive.py`
and the whole `kokertechdfs` GUI (`pyproject.toml:88`, `:102`). The result is a
CI that reports success for the surfaces a lab operator actually runs while
measuring the ones that are convenient.

## Problem and evidence

- **F-13** — `scripts/check_footprint.py:253`: `artifact_violations` skips any
  path that does not exist, and the caller prints `Artifacts inspected: [...]`
  and exits 0. Proved in the scan (§10.4): both a nonexistent path and an empty
  directory produce exit `0` with "No local-only content inside the inspected
  artifacts."
- **F-14** — `.github/workflows/ci.yml:204`: the `windows` job builds a
  wheel/sdist (`:201`) and runs only the source footprint check. The
  `--check-artifacts dist/` step exists solely in the ubuntu `packaging` job
  (`:271`), where a Windows `.pdb` cannot appear. No job in either workflow runs
  `packaging/*.spec`; `pyinstaller` occurs in `ci.yml` only inside comments.
- **F-15** — `pyproject.toml:88` lists `dfs_headless_cli/interactive.py` under
  `[tool.coverage.run].omit`, and `:102` limits `[tool.ty.src].include` to
  `dfs` and `dfs_headless_cli`. The interactive menu (368 lines wiring wallet,
  credential and extraction actions) and `kokertechdfs/` (57 files, the primary
  shipping surface) are therefore outside both gates.

## Requirements

1. **R1 (F-13)** — `check_footprint.py --check-artifacts <path>` must fail with a
   non-zero exit when it inspects zero artifacts, naming the path and stating
   that nothing was inspected. `artifact_violations()` keeps its empty-list
   contract; the defect is at the call site.
2. **R2 (F-13)** — the failure must be pinned by a test that invokes the CLI with
   an absent path and with an empty directory and asserts a non-zero exit plus a
   message that mentions "0 artifacts".
3. **R3 (F-14)** — the `windows` job runs `--check-artifacts dist/` after
   `uv build`, so a symbol file inside a Windows-built wheel fails the job that
   produced it.
4. **R4 (F-15)** — coverage no longer omits `dfs_headless_cli/interactive.py`,
   and the 80% floor still passes. Where the added file drags the total below
   80%, add focused tests for its action-dispatch paths rather than restoring
   the omission.
5. **R5 (F-15)** — `ty` includes `kokertechdfs`; any diagnostics it raises are
   fixed or explicitly recorded in `conductor/tech-stack.md`, not silenced with a
   blanket ignore.

## Acceptance criteria

- R1/R2: `python scripts/check_footprint.py --check --check-artifacts /tmp/nope; echo $?`
  prints an error mentioning zero artifacts and exits **non-zero**; the same
  command against a directory holding a clean wheel still exits **0**.
- R1/R2: `pytest tests/unit/test_footprint_policy.py -q` passes, including the
  new zero-input cases.
- R3: `grep -n "check-artifacts" .github/workflows/ci.yml` shows the step under
  the `windows` job; the workflow still parses
  (`python -c "import yaml,pathlib; yaml.safe_load(pathlib.Path('.github/workflows/ci.yml').read_text())"`).
- R4: `pytest -m "not integration" --cov=dfs --cov=dfs_headless_cli --cov=kokertechdfs --cov-report=term --cov-fail-under=80`
  exits **0** with `interactive.py` no longer in the omit list, and the report's
  missing-lines output shows it is measured.
- R5: `ty check` includes `kokertechdfs` (visible in the summary) and exits
  **0**, or the recorded exception list in `conductor/tech-stack.md` explains
  every remaining diagnostic.

## Non-functional bounds

- No increase in CI wall-clock beyond one `apt`-free step and one artifact walk;
  the Windows artifact check inspects a single wheel and an sdist.
- The gate must fail closed: an unreadable or absent path is an error, never a
  silent pass.

## Out of scope

- Building `packaging/*.spec` in CI (F-14 records it; a PyInstaller build has
  its own runtime cost and belongs to a release track).
- Raising the coverage floor above 80%.
- Adding a new workflow file: the changes extend the existing jobs.
