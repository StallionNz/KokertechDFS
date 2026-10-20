"""Low-cost digital rain for the KokertechDFS matrix theme.

Provides :class:`MatrixRainWidget` — a lightweight QPainter-based
widget that paints falling green glyphs over a transparent background.
Used by the boot splash and the header accent band.

Design constraints:

- The timer stops automatically when the widget is hidden or the
window is minimized, so the animation is decorative and costs
zero CPU when not visible.
- Column layout is recalculated on resize to stay proportional.
- Glyph randomness is seeded for deterministic tests.

Usage::

    from kokertechdfs.matrix.rain import MatrixRainWidget

    rain = MatrixRainWidget(parent=header_widget, opacity=0.10, fps=18)
    rain.setGeometry(header_widget.rect())
    rain.show()
"""

from __future__ import annotations

import random
from typing import Any

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QWidget

from kokertechdfs.theme.tokens import COLORS, FONT_FAMILY_MONO


class MatrixRainWidget(QWidget):
    """Paint restrained falling glyphs with a capped timer.

    The widget owns no application state and stops its timer when hidden or
    unfocused, which keeps the effect decorative rather than a permanent CPU
    cost. ``advance_frame`` is public for deterministic tests.
    """

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        opacity: float = 0.22,
        fps: int = 30,
        column_width: int = 14,
        seed: int | None = None,
    ) -> None:
        super().__init__(parent)
        self._opacity = max(0.0, min(1.0, opacity))
        self._column_width = max(8, column_width)
        self._random = random.Random(seed)
        self._columns: list[dict[str, Any]] = []
        self._frame_count = 0
        self._timer = QTimer(self)
        self._timer.setInterval(max(16, round(1000 / max(1, fps))))
        self._timer.timeout.connect(self.advance_frame)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self._reset_columns()
        self._sync_timer()

    def _reset_columns(self) -> None:
        count = max(1, self.width() // self._column_width)
        self._columns = [
            {
                "head": self._random.uniform(-self.height(), 0),
                "speed": self._random.uniform(1.0, 3.0),
                "length": self._random.randint(5, 16),
            }
            for _ in range(count)
        ]

    def _sync_timer(self) -> None:
        if self.isVisible() and not self.window().isMinimized():
            self._timer.start()
        else:
            self._timer.stop()

    def advance_frame(self) -> None:
        """Advance the animation by one frame and schedule a repaint."""
        if not self.isVisible() or self.window().isMinimized():
            self._timer.stop()
            return
        if not self._columns:
            self._reset_columns()
        for column in self._columns:
            column["head"] += column["speed"]
            if column["head"] - column["length"] * 14 > self.height():
                column["head"] = self._random.uniform(-self.height(), 0)
        self._frame_count += 1
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt naming
        if not self._columns:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, False)
        font = QFont(FONT_FAMILY_MONO)
        font.setPixelSize(12)
        painter.setFont(font)
        for index, column in enumerate(self._columns):
            x = index * self._column_width
            head = float(column["head"])
            length = int(column["length"])
            for offset in range(length):
                y = int(head - offset * 14)
                if y < 0 or y > self.height():
                    continue
                strength = max(0.05, 1.0 - offset / max(1, length))
                color = QColor(COLORS["accent"])
                color.setAlphaF(self._opacity * strength)
                painter.setPen(color)
                glyph = self._random.choice("01ABCDEF#$%")
                painter.drawText(x, y, glyph)
        painter.end()

    def showEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().showEvent(event)
        self._reset_columns()
        self._sync_timer()

    def hideEvent(self, event) -> None:  # noqa: N802 - Qt naming
        self._timer.stop()
        super().hideEvent(event)

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().resizeEvent(event)
        self._reset_columns()

    @property
    def frame_count(self) -> int:
        """Return the number of frames advanced."""
        return self._frame_count

    @property
    def animation_timer(self) -> QTimer:
        """Expose the timer for tests and lifecycle ownership."""
        return self._timer
