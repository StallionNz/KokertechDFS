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


@pytest.fixture(scope="session", autouse=True)
def _free_qt_garbage_once_on_the_event_loop_thread(qapp) -> Iterator[None]:
    """Free the run's leftover Qt objects once, on the GUI thread, at the end.

    Two measured failures shape this fixture, and they pull in opposite
    directions.

    **Why collection cannot be left automatic.** Python's cyclic collector runs
    during allocation, and in these tests the allocator is often a background
    thread: the device poller and the record verifier both build rows there. A
    PySide6 wrapper freed on that thread deletes its C++ object off the thread
    that owns it, and the next ``processEvents`` walks a widget Qt has already
    destroyed — an access violation that kills the interpreter, not a test.
    Measured on 3.12.10 with the eight GUI modules that reproduce it: 6/6 runs
    died with the collector on, 0/6 with it disabled.

    **Why it cannot be collected after every test either.** That was this
    fixture's previous shape, and on 3.12.10 it still killed the run: the
    whole-tree GUI set died with ``0xC0000374`` (Windows heap corruption) inside
    the teardown ``gc.collect()``, at whichever test happened to allocate when
    the heap noticed, so it moved between runs and read as flakiness. Bisected:
    ``pytest tests/gui`` passed, ``pytest tests/gui tests/unit -m gui`` passed,
    ``pytest tests -m gui`` died 3/3 — the collection a module imports is what
    tips it. Disabling the collector for the run and collecting once at the end
    passed that same full set, and the same evidence frees cleanly there.

    So the collector is off for the session and runs once, on the GUI thread,
    after the last test: neither a worker thread nor a mid-run collection ever
    frees a Qt wrapper. Explicit ``gc.collect()`` calls in tests still work.

    What this does *not* establish: which object graph is being freed when the
    heap notices, so the underlying lifetime bug is still open. Deferring the
    free is what removes the crash, and the deferral is honest about being one.
    """
    was_enabled = gc.isenabled()
    gc.disable()
    yield
    if was_enabled:
        gc.enable()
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
