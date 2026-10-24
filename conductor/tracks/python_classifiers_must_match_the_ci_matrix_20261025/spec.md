# Feature Specification: Classify every Python version the CI matrix proves

## Overview

`pyproject.toml:22` lists `"Programming Language :: Python :: 3.12"` as the only version classifier, beside `requires-python = ">=3.12"`. The archived CI spec's criterion is that "requires-python and the classifiers agree with what the matrix proves", and `.github/workflows/ci.yml` runs `python-version: ["3.12", "3.13", "3.14"]`. A user on 3.13 or 3.14 reads published metadata that says the project supports only 3.12, and packaging policy or dependency scanners built on classifiers disagree with what CI proves.

## Goals

- The classifiers name every version the matrix runs, so the published metadata matches the proof.

## Scope

**In:** the `classifiers` list in `pyproject.toml`.
**Out:** `requires-python`, the CI matrix, and the version-sync checks.

## Acceptance criteria

- [ ] `./.venv/Scripts/python.exe -c "import tomllib; print(tomllib.load(open('pyproject.toml','rb'))['project']['classifiers'])" | grep -c 'Python :: 3\.1[34]'` returns 2.
- [ ] `tests/unit/test_version_sync.py` still passes.
