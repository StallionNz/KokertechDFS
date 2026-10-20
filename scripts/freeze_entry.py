"""PyInstaller entry point for the KokertechDFS desktop app.

Frozen-build glue: PyInstaller needs a real script to analyze, and the
``kokertechdfs.launcher`` module is the app's true entry point (same one
behind ``python -m kokertechdfs`` and the ``kokertechdfs`` console script).

Engine imports are deferred inside the launcher (fast startup), but
PyInstaller's static analysis still follows them, so the whole ``dfs``
engine, ``dfs_headless_cli``, and the Rust ``dfs_core`` extension are
collected automatically.
"""

from __future__ import annotations

from kokertechdfs.launcher import main

if __name__ == "__main__":
    raise SystemExit(main())
