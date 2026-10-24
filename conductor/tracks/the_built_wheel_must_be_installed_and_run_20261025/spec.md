# Feature Specification: Install the built wheel and run its entry point

## Overview

`.github/workflows/ci.yml:202` and `:275` run `uv build`, and the only step that touches the result is `scripts/check_footprint.py --check-artifacts dist/`. Nothing installs `dist/*.whl` or invokes the installed `dfs` script, so a packaging change that drops `dfs_headless_cli` from `[tool.maturin].python-packages`, or breaks the `[project.scripts]` entry point, passes every gate and reaches users as an ImportError.

## Goals

- The wheel is installed into a clean environment and its console script is started before the build is called good.

## Scope

**In:** `.github/workflows/ci.yml` (the packaging job).
**Out:** publishing the wheel, which REL-4 owns.

## Acceptance criteria

- [ ] After `uv build`, a throwaway venv installs the wheel from `dist/` and runs `dfs --version` and one case command with exit 0.
- [ ] Removing `dfs_headless_cli` from `python-packages` makes the new step fail.
- [ ] Restoring it makes the step pass.
