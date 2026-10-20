from __future__ import annotations

import contextlib
import pathlib
import shutil
from collections.abc import Callable

_temp_paths: set[pathlib.Path] = set()
_terminal_cleanup_callbacks: list[Callable[[], None]] = []


def register_temp_path(path: pathlib.Path) -> None:
    _temp_paths.add(path)


def unregister_temp_path(path: pathlib.Path) -> None:
    _temp_paths.discard(path)


def register_terminal_cleanup(callback: Callable[[], None]) -> None:
    """Register a callback to restore terminal state on cleanup."""
    _terminal_cleanup_callbacks.append(callback)


def cleanup_all() -> None:
    # Restore terminal first
    for callback in _terminal_cleanup_callbacks:
        with contextlib.suppress(Exception):  # noqa: S110, SIM105 — best-effort cleanup
            callback()

    # Then clean up temp paths
    for path in list(_temp_paths):
        try:
            if path.is_dir():
                shutil.rmtree(path, ignore_errors=True)
            else:
                with contextlib.suppress(Exception):
                    path.unlink(missing_ok=True)
        finally:
            _temp_paths.discard(path)
