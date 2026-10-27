# Feature Specification: Declare the engine as a dependency of the GUI package

## Overview

`kokertechdfs/pyproject.toml:15` declares `dependencies = ["PySide6>=6.6"]` and the console script `kokertechdfs = "kokertechdfs.launcher:main"`, while the package imports the engine at module scope (`from dfs.core.console import NO_CONSOLE_FLAG` at `kokertechdfs/exports.py:47`). A clean `pip install kokertechdfs` therefore installs a GUI that fails immediately with `ModuleNotFoundError: No module named 'dfs'`; the PyInstaller bundle hides this from CI.

## Goals

- The GUI package's metadata describes what it actually needs, or the package stops claiming to be independently installable.

## Scope

**In:** `kokertechdfs/pyproject.toml` and the packaging metadata check.
**Out:** how the bundle vendors the engine.

## Acceptance criteria

- [ ] `python -m venv /tmp/g && /tmp/g/bin/pip install ./kokertechdfs && /tmp/g/bin/kokertechdfs --version` exits 0, or the package no longer publishes installable metadata.
- [ ] The declared engine version matches the release version.
- [ ] A test or CI step proves the install-and-run path rather than relying on the bundle.
