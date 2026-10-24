# Implementation Plan: Keep the 80% coverage floor in the config, not only in the CI command

**Track:** the_coverage_floor_must_live_in_the_config_20261025
**Source finding:** REL-8 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Run the coverage command locally on a tree below 80% and confirm it exits 0.

## Phase 2: Change

- [ ] Add `fail_under = 80` under `[tool.coverage.report]` and drop `--cov-fail-under=80` from the CI step.

## Phase 3: Verify

- [ ] The local run at 79% now exits non-zero; the CI step still fails at the same point.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- `fail_under` applies to every `coverage report` invocation, including the narrow runs contributors use while debugging; the floor must not make a single-module report fail misleadingly.
