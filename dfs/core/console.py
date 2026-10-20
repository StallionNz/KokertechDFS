"""Shared subprocess helpers for windowed GUI apps."""

from __future__ import annotations

import os
import subprocess

if os.name == "nt":
    # A windowed GUI app that spawns console-subsystem children (e.g. adb.exe)
    # without this flag flashes a console window for every invocation.
    NO_CONSOLE_FLAG: int = subprocess.CREATE_NO_WINDOW  # type: ignore[attr-defined]
else:
    NO_CONSOLE_FLAG: int = 0
