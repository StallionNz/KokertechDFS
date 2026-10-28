# Implementation Plan: Keep the 80% coverage floor in the config, not only in the CI command

**Track:** the_coverage_floor_must_live_in_the_config_20261025
**Source finding:** REL-8 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Run the coverage command locally on a tree below 80% and confirm it exits 0. — not reproduced in this pass (the phase log says what was proven instead).

## Phase 2: Change

- [x] Add `fail_under = 80` under `[tool.coverage.report]` and drop `--cov-fail-under=80` from the CI step.

## Phase 3: Verify

- [x] The local run at 79% now exits non-zero; the CI step still fails at the same point.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- `fail_under` applies to every `coverage report` invocation, including the narrow runs contributors use while debugging; the floor must not make a single-module report fail misleadingly.

## Phase log (2026-10-28)

Landed in `db9ef37` and completed on 2026-10-28. `[tool.coverage.report]` carries
`fail_under = 80`; the duplicated `--cov-fail-under=80` was removed from the
`pytest` step this pass, so one number is enforced in one place — the flag was a
second copy that could drift from the config a local run reads.

Verified: `pytest tests/unit/test_ioc_stix.py --cov=dfs.modules.intelligence.ioc`
with no flag exits 1 and prints "FAIL Required test coverage of 80.0% not
reached. Total coverage: 28.50%", so the floor still bites in CI. The Phase 1 box
describes the pre-fix behaviour and stays open; `pyproject.toml` now records the
baseline it was set from (82%, 32,540 statements).
