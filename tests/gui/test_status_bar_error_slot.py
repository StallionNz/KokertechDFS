"""A failure on the status line must outlast the next announcement.

``StatusBar`` keeps one label for two kinds of news, and ``set_message`` writes
it as readily as ``set_error`` does — so the durable failure the 2026-10-31 fix
introduced (``duration_ms=0`` on a failed quick action) survived exactly until
the next "Screenshot running…" or "Loaded 12 modules", which repainted the same
label in the accent colour.  The bar now gives the error precedence: only
another error, its own timeout, or an explicit ``set_error("")`` releases the
slot.  These tests pin the rule and the three controls that keep it from being
implemented as "drop every message".
"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.gui

ERROR = "Screenshot failed: no device attached"


def _bar():
    from kokertechdfs.ui.status_bar import StatusBar

    return StatusBar()


def test_an_error_survives_the_next_message(qapp) -> None:
    bar = _bar()
    bar.set_error(ERROR, duration_ms=0)
    error_style = bar._msg_label.styleSheet()

    bar.set_message("Screenshot running…", duration_ms=0)

    assert bar._msg_label.text() == ERROR, "a message replaced a durable failure"
    assert bar._msg_label.styleSheet() == error_style, "the failure lost its error colour"
    assert bar._msg_label.accessibleName() == "Error message"
    bar.close()


def test_a_message_still_replaces_a_message(qapp) -> None:
    bar = _bar()
    bar.set_message("Loaded 12 modules", duration_ms=0)
    bar.set_message("Case opened", duration_ms=0)

    assert bar._msg_label.text() == "Case opened"
    assert bar._msg_label.accessibleName() == "Status message"
    bar.close()


def test_another_error_replaces_an_error(qapp) -> None:
    bar = _bar()
    bar.set_error(ERROR, duration_ms=0)
    bar.set_error("Export failed: no space left", duration_ms=0)

    assert bar._msg_label.text() == "Export failed: no space left"
    bar.close()


def test_an_error_is_dismissed_explicitly(qapp) -> None:
    bar = _bar()
    bar.set_error(ERROR, duration_ms=0)

    bar.set_error("")

    assert bar._msg_label.text() == ""
    assert bar._msg_label.accessibleName() == "Status message"
    bar.set_message("Loaded 12 modules", duration_ms=0)
    assert bar._msg_label.text() == "Loaded 12 modules", "the slot stayed closed after dismissal"
    bar.close()


def test_a_temporary_error_releases_the_slot_when_it_expires(qapp) -> None:
    bar = _bar()
    bar.set_error(ERROR, duration_ms=10)

    # What the message timer calls when it fires; the test does not sleep 10 ms.
    bar._clear_message()

    bar.set_message("Loaded 12 modules", duration_ms=0)
    assert bar._msg_label.text() == "Loaded 12 modules"
    bar.close()
