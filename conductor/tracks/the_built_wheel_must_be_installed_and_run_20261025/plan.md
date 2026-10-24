# Implementation Plan: Install the built wheel and run its entry point

**Track:** the_built_wheel_must_be_installed_and_run_20261025
**Source finding:** REL-5 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Confirm the packaging job's steps after `uv build` and that none installs the wheel.

## Phase 2: Change

- [ ] Add a step that creates a clean venv, installs `dist/*.whl`, and runs `dfs --version` plus one case command.

## Phase 3: Verify

- [ ] Break `python-packages` deliberately: the step fails. Restore it: the step passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; the workflow itself must parse.

## Risks

- Installing the wheel in the same environment as the source checkout can import the tree instead of the wheel; the step must use a fresh venv and run with its own interpreter.
