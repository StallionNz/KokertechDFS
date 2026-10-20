"""PyInstaller entry point for the ``dfs`` engine CLI.

Companion to :mod:`freeze_entry` (the GUI). Frozen into the same onedir
bundle as a second executable so the CLI actions (``case init``,
``case register``, ``report generate``, ...) work from the distributable
without a Python install.
"""

from __future__ import annotations

from dfs_headless_cli.main import cli

if __name__ == "__main__":
    raise SystemExit(cli())
