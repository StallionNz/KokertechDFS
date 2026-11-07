"""Terminal-style status bar for the main window.

Displays device count, case info, and keyboard shortcut hints in a
single monospace line — echoing the TUI's status line language.

Layout (left to right):

- **Device count** — ``● 2 devices`` (green when > 0, dim when 0).
  Only re-renders when the count actually changes to avoid flicker.

- **Case label** — ``case CASE-001`` or ``no case``.

- **Keyboard hints** — ``[F5 refresh] [Ctrl+N new project] [Ctrl+F search]``.

- **Temporary message** — ``set_message(text, duration_ms)`` shows a
transient status message (e.g. "Loaded 12 modules") that clears
automatically.

- **Error** — ``set_error(text, duration_ms)`` owns the same label with
precedence: while an error shows, ``set_message`` is dropped (not queued),
and only another error, the error's own timeout, or ``set_error("")``
releases it. One slot, two kinds of news, and the failure outranks the
announcement — otherwise a durable failure survived until somebody said
"Case opened" (scan F-24).

Key methods:

- :meth:`update_device_count` — update the device indicator (skips
if unchanged).

- :meth:`update_case` — update the case label.

- :meth:`set_message` — show a temporary status message, unless an error owns
  the label.

- :meth:`set_error` — show an error, which a later message cannot replace.

- :meth:`set_busy` — append/clear the busy indicator (⏳).

Usage::

    from kokertechdfs.ui.status_bar import StatusBar

    status = StatusBar()
    status.update_device_count(2)
    status.update_case("CASE-001")
    status.set_message("Action completed", duration_ms=3000)
"""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QLabel, QStatusBar, QWidget

from kokertechdfs.theme.tokens import (
    COLORS,
    FONT_FAMILY_MONO,
    FONT_SIZE_SM,
    STATUSBAR_HEIGHT,
    badge_style,
)

_MONO = f"font-family: {FONT_FAMILY_MONO};"


class StatusBar(QStatusBar):
    """Terminal-style status bar with green-on-black indicators."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(STATUSBAR_HEIGHT)
        self._last_device_count: int = -1
        # True while an error owns the message label, so a later announcement
        # cannot repaint it as a success (scan F-24).
        self._error_showing: bool = False
        self.setStyleSheet(f"""
            QStatusBar {{
                background: {COLORS["bg_elevated"]};
                border-top: 1px solid {COLORS["border"]};
                color: {COLORS["text_secondary"]};
                font-size: {FONT_SIZE_SM}px;
                font-family: {FONT_FAMILY_MONO};
            }}
        """)

        # Left side: primary info
        self._device_label = QLabel("● 0 devices")
        self._device_label.setStyleSheet(self._indicator_style(COLORS["text_dim"]))
        self._device_label.setAccessibleName("Connected devices")
        self.addWidget(self._device_label, 1)

        self._case_label = QLabel("")
        self._case_label.setStyleSheet(self._indicator_style(COLORS["text_dim"]))
        self._case_label.setAccessibleName("Active case")
        self.addWidget(self._case_label, 1)

        # Audit-trail verdict for the active case. The reader has always computed
        # it; nothing in this package displayed it (scan F-11).
        self._record_label = QLabel("")
        self._record_label.setStyleSheet(self._indicator_style(COLORS["text_dim"]))
        self._record_label.setAccessibleName("Case record: no case")
        self.addWidget(self._record_label, 1)

        self._demo_label = QLabel("DEMO")
        self._demo_label.setStyleSheet(badge_style(COLORS["error"]))
        self._demo_label.setAccessibleName("Demo mode active")
        self._demo_label.setVisible(False)
        self.addWidget(self._demo_label, 0)

        self._advanced_label = QLabel("ADVANCED")
        self._advanced_label.setStyleSheet(badge_style(COLORS["warning"]))
        self._advanced_label.setAccessibleName("Advanced mode active")
        self._advanced_label.setVisible(False)
        self.addWidget(self._advanced_label, 0)

        # Busy indicator — separate label to avoid mutating device text
        self._busy_label = QLabel("")
        self._busy_label.setStyleSheet(self._indicator_style(COLORS["warning"]))
        self._busy_label.setAccessibleName("Processing indicator")
        self._busy_label.setVisible(False)
        self.addWidget(self._busy_label, 0)

        # Right side: shortcuts with accent-colored key names
        self._shortcuts_label = QLabel(
            "<span style='color: #668866'>[</span>"
            "<span style='color: #00ff41'>F5</span>"
            "<span style='color: #668866'> refresh</span>  "
            "<span style='color: #668866'>[</span>"
            "<span style='color: #00ff41'>Ctrl+N</span>"
            "<span style='color: #668866'> new project</span>  "
            "<span style='color: #668866'>[</span>"
            "<span style='color: #00ff41'>Ctrl+F</span>"
            "<span style='color: #668866'> search</span>  "
            "<span style='color: #668866'>[</span>"
            "<span style='color: #00ff41'>Ctrl+W</span>"
            "<span style='color: #668866'> close</span>  "
            "<span style='color: #668866'>[</span>"
            "<span style='color: #00ff41'>Ctrl+Q</span>"
            "<span style='color: #668866'> quit]</span>"
        )
        self._shortcuts_label.setStyleSheet(self._indicator_style(COLORS["text_dim"]))
        self._shortcuts_label.setAccessibleName("Keyboard shortcuts")
        self.addPermanentWidget(self._shortcuts_label)

        # Temporary message label
        self._msg_label = QLabel("")
        self._msg_label.setStyleSheet(self._indicator_style(COLORS["accent"]))
        self._msg_label.setAccessibleName("Status message")
        self.addPermanentWidget(self._msg_label)
        self._message_timer = QTimer(self)
        self._message_timer.setSingleShot(True)
        self._message_timer.timeout.connect(self._clear_message)

    def update_device_count(self, count: int) -> None:
        """Update the device count indicator."""
        if count == self._last_device_count:
            return
        self._last_device_count = count
        if count == 0:
            color = COLORS["text_dim"]
            text = "● 0 devices"
        elif count == 1:
            color = COLORS["accent"]
            text = "● 1 device"
        else:
            color = COLORS["accent"]
            text = f"● {count} devices"
        self._device_label.setText(text)
        self._device_label.setStyleSheet(self._indicator_style(color))

    def update_case(self, case_id: str | None) -> None:
        """Update the case indicator."""
        if case_id:
            self._case_label.setText(f"case {case_id}")
            self._case_label.setStyleSheet(self._indicator_style(COLORS["text_primary"]))
        else:
            self._case_label.setText("no case")
            self._case_label.setStyleSheet(self._indicator_style(COLORS["text_dim"]))

    def update_case_record(self, status: str | None, broken_at: int | None = None) -> None:
        """Show the active case's audit-trail verdict, and where it broke.

        ``status`` is ``None`` when no case is active; ``broken_at`` is the
        zero-based record index where verification stopped, shown 1-based because
        that is how an examiner counts rows.
        """
        if status is None:
            self._record_label.setText("")
            self._record_label.setAccessibleName("Case record: no case")
            self._record_label.setStyleSheet(self._indicator_style(COLORS["text_dim"]))
            return
        if status == "failed" and broken_at is not None:
            text = f"record failed at #{broken_at + 1}"
        elif status == "checking":
            # The verdict is computed off the UI thread and would otherwise show
            # the previous case's answer, or nothing, while the read runs.
            text = "record checking…"
        else:
            text = f"record {status}"
        self._record_label.setText(text)
        if status in {"failed", "unverified", "invalid"}:
            color = COLORS["error"]
        elif status == "ok":
            color = COLORS["accent"]
        else:
            color = COLORS["text_dim"]
        self._record_label.setStyleSheet(self._indicator_style(color))
        self._record_label.setAccessibleName(f"Case record: {text}")

    def set_message(self, text: str, duration_ms: int = 3000) -> None:
        """Show a temporary status message owned by this status bar.

        Dropped while an error is showing.  The alternative a reader expects —
        queue the message and show it when the error clears — would replay an
        announcement after news that has superseded it, so the message is
        discarded and the failure stays until it is replaced, dismissed or
        timed out.
        """
        if self._error_showing:
            return
        self._message_timer.stop()
        self._msg_label.setText(text)
        self._msg_label.setStyleSheet(self._indicator_style(COLORS["accent"]))
        if duration_ms > 0:
            self._message_timer.start(duration_ms)

    def set_error(self, text: str, duration_ms: int = 8000) -> None:
        """Show a persistent error message with a longer timeout.

        ``duration_ms=0`` makes it durable — a failed action's only record — and
        it then outranks every status message until another error replaces it
        or ``set_error("")`` dismisses it.
        """
        self._message_timer.stop()
        if not text:
            self._release_error()
            return
        self._error_showing = True
        self._msg_label.setText(text)
        self._msg_label.setStyleSheet(self._indicator_style(COLORS["error"]))
        self._msg_label.setAccessibleName("Error message")
        if duration_ms > 0:
            self._message_timer.start(duration_ms)

    def _release_error(self) -> None:
        """Clear the label and hand the slot back to ``set_message``."""
        self._error_showing = False
        self._msg_label.setText("")
        self._msg_label.setStyleSheet(self._indicator_style(COLORS["accent"]))
        self._msg_label.setAccessibleName("Status message")

    def _clear_message(self) -> None:
        self._release_error()

    def set_demo(self, enabled: bool) -> None:
        """Show or hide the DEMO badge."""
        self._demo_label.setVisible(enabled)

    def set_advanced(self, enabled: bool) -> None:
        """Show or hide the ADVANCED badge."""
        self._advanced_label.setVisible(enabled)

    def set_busy(self, busy: bool) -> None:
        """Show/hide the busy indicator."""
        self._busy_label.setVisible(busy)
        if busy:
            self._busy_label.setText("⏳")
        else:
            self._busy_label.setText("")

    @staticmethod
    def _indicator_style(color: str) -> str:
        return f"""
            color: {color};
            font-size: {FONT_SIZE_SM}px;
            font-family: {FONT_FAMILY_MONO};
            background: transparent;
            padding: 0 8px;
        """
