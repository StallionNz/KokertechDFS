# Implementation Plan: Classify every Python version the CI matrix proves

**Track:** python_classifiers_must_match_the_ci_matrix_20261025
**Source finding:** SPEC-6 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Axis:** spec

## Phase 1: Confirm

- [ ] Read the classifier list in `pyproject.toml` and the matrix in `.github/workflows/ci.yml`; confirm the two disagree today. — not reproduced in this pass (the phase log says what was proven instead).

## Phase 2: Change

- [x] Add `"Programming Language :: Python :: 3.13"` and `"Programming Language :: Python :: 3.14"` to the classifiers in `pyproject.toml`.

## Phase 3: Verify

- [x] `./.venv/Scripts/python.exe -c "import tomllib; print(tomllib.load(open('pyproject.toml','rb'))['project']['classifiers'])"` shows all three versions.
- [x] Run `./.venv/Scripts/python.exe -m pytest tests/unit/test_version_sync.py`.

## Risks

- Adding a classifier for a version the matrix later drops would overstate support; the list must follow the matrix, not lead it.

## Phase log (2026-10-28)

Landed in `db9ef37`. `pyproject.toml` now classifies
`Programming Language :: Python :: 3.12`, `3.13` and `3.14`, matching the three
legs of the `python` matrix in `.github/workflows/ci.yml`; `tests/unit/test_version_sync.py`
passes, and `tomllib` reads all three classifiers back. The Phase 1 box stays
open because it records the disagreement as it stood before the fix.
