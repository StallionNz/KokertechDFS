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

import gc
from collections.abc import Callable, Iterator
from typing import Any

import pytest


@pytest.fixture(autouse=True)
def _free_qt_garbage_on_the_event_loop_thread(qapp) -> Iterator[None]:
    """Free a test's leftover Qt objects on the GUI thread, not in a worker.

    Python's cyclic collector runs during allocation, and in these tests the
    allocator is often a background thread: the device poller and the record
    verifier both build rows there. A PySide6 wrapper freed on that thread
    deletes its C++ object off the thread that owns it, and the next
    ``processEvents`` walks a widget Qt has already destroyed — an access
    violation that kills the interpreter, not a test failure.

    Measured on Python 3.12.10 with the eight GUI modules that reproduce it:
    6/6 runs died with the collector on, 0/6 with it disabled. Collecting at
    teardown keeps the same garbage from surviving into the next test, where a
    worker thread would be the one to free it. The collector stays enabled; only
    the thread that runs it is chosen here.
    """
    yield
    qapp.processEvents()
    gc.collect()
    qapp.processEvents()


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
