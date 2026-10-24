# Feature Specification: Budget the size of the delivered bundle

## Overview

`scripts/check_footprint.py:48` sets `MAX_SOURCE_BYTES = 40 * 1024 * 1024` for the source footprint, and `"dist"` is listed in `LOCAL_ONLY_DIRS` (line 93), so the delivered bundle is excluded from every budget; `--check-artifacts` scans built artifacts for forbidden members, not for growth. A PySide6 upgrade, a bundled docs tree or an accidentally included dependency can grow the onedir bundle while CI stays green.

## Goals

- The artifact users download has a stated ceiling, measured by the build that produces it.

## Scope

**In:** `scripts/check_footprint.py`, the packaging job, and the documented budget.
**Out:** the source-tree budget, which already exists.

## Acceptance criteria

- [ ] The bundle build records `du -sb dist/kokertechdfs` and fails above a stated ceiling.
- [ ] The ceiling is documented with the reason it has that value.
- [ ] Adding 100 MB of fixtures to the spec fails the new check.
