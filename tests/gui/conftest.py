"""Shared lifecycle guard for GUI tests.

The session-scoped ``qapp`` lives in the repository-root ``conftest.py``; this
file adds the one thing individual modules kept hand-rolling: a guaranteed
teardown for widgets that start background work.  Qt aborts the whole
interpreter when a running ``QThread`` is destroyed, and this suite has already
paid for that class of failure twice (the dropped ``DiagnosticWorker`` and the
``test_device_panel`` teardown race), so a test hands its widget to
:func:`tracked <tracked_widgets>` and cleanup happens in reverse order even
when an assertion fails.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

import pytest


@pytest.fixture
def tracked(qapp) -> Iterator[Callable[[Any], Any]]:
    """Register widgets for stop/close on teardown; returns the widget."""

    created: list[Any] = []

    def register(widget: Any) -> Any:
        created.append(widget)
        return widget

    yield register

    for widget in reversed(created):
        stop = getattr(widget, "stop", None)
        if callable(stop):
            stop()
        close = getattr(widget, "close", None)
        if callable(close):
            close()
    qapp.processEvents()
