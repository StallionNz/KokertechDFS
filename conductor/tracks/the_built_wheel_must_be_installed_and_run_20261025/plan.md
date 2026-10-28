# Implementation Plan: Install the built wheel and run its entry point

**Track:** the_built_wheel_must_be_installed_and_run_20261025
**Source finding:** REL-5 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Confirm the packaging job's steps after `uv build` and that none installs the wheel.

## Phase 2: Change

- [x] Add a step that creates a clean venv, installs `dist/*.whl`, and runs `dfs --version` plus one case command.

## Phase 3: Verify

- [ ] Break `python-packages` deliberately: the step fails. Restore it: the step passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; the workflow itself must parse. — the workflow parses with `yaml.safe_load`; `tests/unit/test_packaging_specs.py` and `tests/unit/test_footprint_policy.py` pass; ruff, format and `ty` clean; `scripts/check_doc_paths.py` ok.

## Risks

- Installing the wheel in the same environment as the source checkout can import the tree instead of the wheel; the step must use a fresh venv and run with its own interpreter.

## Phase log (2026-10-25)

**Nothing here has been executed.** No workflow has run (the repository has no
remote).

Phase 1 was done by reading `.github/workflows/ci.yml`: after `uv build`, the
`packaging` job ran `check_footprint.py --check`, `--check-artifacts dist/` and
`pin_frida_bridge.py --check`, and nothing installed `dist/*.whl` or invoked the
`dfs` console script.

Phase 2 added one step to the end of the `packaging` job, "Install the built
wheel in a clean environment and run it": `set -euo pipefail`, `uv venv
"$RUNNER_TEMP/wheel-smoke"`, `uv pip install --python
"$RUNNER_TEMP/wheel-smoke/bin/python" dist/dfs-*.whl`, then `cd
"$RUNNER_TEMP"` — a directory with no checkout in it, so the source tree cannot
stand in for the wheel — and `dfs --version`, `dfs case init --case-id
WHEEL-SMOKE --examiner CI --title "Wheel smoke" --output
"$RUNNER_TEMP/wheel-smoke-case"`, `dfs case manifest --case-dir
"$RUNNER_TEMP/wheel-smoke-case" --format text`. `-e` means the first non-zero
exit fails the step.

The deliberate-break check (remove `dfs_headless_cli` from
`[tool.maturin].python-packages`, confirm the step fails, restore) has **not**
been done: it needs the runner.

Updated 2026-10-26: the YAML parses (`yaml.safe_load`) and the packaging/footprint
tests pass locally. The step itself has still never run — `python-packages` was
not broken on purpose, and no wheel was built or installed here.

Updated 2026-10-28: the step's `dfs --version` printed the installed line and
compared it with nothing — the same defect the bundle gate now rejects, where a
1.2.0 artifact answers `--version` while a 1.3.0 wheel ships beside it. It now runs
`scripts/check_bundle_version.py --exe "$RUNNER_TEMP/wheel-smoke/bin/dfs"`, which
requires both numbers on the line to equal `[project].version` and exits 2 when
the script is absent or its output is not a version line, so a wheel left in
`dist/` from a previous version fails instead of logging. Pinned by
`tests/unit/test_bundle_version_gate.py`. The deliberate-break box above is still
open: it needs a runner.
