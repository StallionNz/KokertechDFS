# Feature Specification: Stop the bundle build deleting unrelated dist/ artifacts

## Overview

`packaging/clean_dist.py:52` runs `shutil.rmtree(target)` for the whole `dist/` directory, and `packaging/kokertechdfs.spec:90` calls it before analysis. CI's packaging job builds the wheel and sdist into that same `dist/` and inspects them with `--check-artifacts dist/`. A release engineer who runs `uv build` and then `pyinstaller packaging/kokertechdfs.spec` in the same checkout loses the wheels without being asked, with only a `clean-dist: removed …` line in a long PyInstaller log.

## Goals

- A bundle build removes only its own output and refuses to discard other release artifacts silently.

## Scope

**In:** `packaging/clean_dist.py`, both specs' clean step, and `tests/unit/test_packaging_specs.py`.
**Out:** the PyInstaller output layout and the wheel build.

## Acceptance criteria

- [ ] `uv build && pyinstaller packaging/kokertechdfs.spec` leaves `dist/*.whl` and `dist/*.tar.gz` in place while the bundle is rebuilt from scratch.
- [ ] A `dist/` holding wheels is either preserved or the build refuses to continue with a message naming what it would delete.
- [ ] A test pins the narrower target set.
