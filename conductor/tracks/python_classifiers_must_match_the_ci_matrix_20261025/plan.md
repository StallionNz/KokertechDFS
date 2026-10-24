# Implementation Plan: Classify every Python version the CI matrix proves

**Track:** python_classifiers_must_match_the_ci_matrix_20261025
**Source finding:** SPEC-6 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Axis:** spec

## Phase 1: Confirm

- [ ] Read the classifier list in `pyproject.toml` and the matrix in `.github/workflows/ci.yml`; confirm the two disagree today.

## Phase 2: Change

- [ ] Add `"Programming Language :: Python :: 3.13"` and `"Programming Language :: Python :: 3.14"` to the classifiers in `pyproject.toml`.

## Phase 3: Verify

- [ ] `./.venv/Scripts/python.exe -c "import tomllib; print(tomllib.load(open('pyproject.toml','rb'))['project']['classifiers'])"` shows all three versions.
- [ ] Run `./.venv/Scripts/python.exe -m pytest tests/unit/test_version_sync.py`.

## Risks

- Adding a classifier for a version the matrix later drops would overstate support; the list must follow the matrix, not lead it.
