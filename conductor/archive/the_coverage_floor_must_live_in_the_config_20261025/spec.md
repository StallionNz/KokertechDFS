# Feature Specification: Keep the 80% coverage floor in the config, not only in the CI command

## Overview

`pyproject.toml:90` sets `skip_covered`, `show_missing` and `exclude_lines` under `[tool.coverage.report]` but no `fail_under`. The floor exists only as `--cov-fail-under=80` in the CI pytest step (`.github/workflows/ci.yml:144`). A contributor running the coverage command locally gets a number that never fails, and any other consumer of the coverage config has no floor at all.

## Goals

- The threshold is a property of the project's coverage configuration, and CI does not have to restate it.

## Scope

**In:** `pyproject.toml` and `.github/workflows/ci.yml`.
**Out:** the coverage target and the measured percentage.

## Acceptance criteria

- [ ] `fail_under = 80` is set under `[tool.coverage.report]`.
- [ ] A local run at 79% exits non-zero.
- [ ] The CI step still fails at the same point after the inline flag is removed.
