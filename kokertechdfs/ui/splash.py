"""Animated boot splash for the KokertechDFS desktop launcher.

:class:`BootSplash` is a borderless, translucent overlay that shows
the product name and a progress indicator over a matrix rain animation
during startup.  It is created by :mod:`kokertechdfs.launcher` and
displayed for a configurable duration (default 1200 ms) before fading out.

Key behavior:

- **Main window appears first** — the launcher calls
``splash.show_main_window(window)`` before showing the splash, so
the main window is painted immediately (frozen Windows builds must
not depend on an animation to reveal UI).

- **Rain pauses when unfocused** — the decorative rain stops when
the splash loses window activation (e.g. another window steals focus).
The progress timer continues so startup completes on schedule.

- **Opacity fade** — the splash fades out over 180 ms using
``QPropertyAnimation`` on ``windowOpacity``.

- **Platform-aware** — skips opacity animation on offscreen/minimal
platforms (headless CI).

Signals:

- ``finished()`` — emitted when the splash completes (after fade or
immediate on non-opacity platforms).

Usage::

    from kokertechdfs.ui.splash import BootSplash

    splash = BootSplash(duration_ms=1200)
    splash.show_main_window(main_window)  # connect finished → show
    splash.show()
"""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from kokertechdfs.matrix.rain import MatrixRainWidget
from kokertechdfs.theme.tokens import COLORS, FONT_FAMILY, FONT_SIZE_TITLE


class BootSplash(QWidget):
    """Borderless splash that reveals the product identity over matrix rain."""

    finished = Signal()

    def __init__(self, *, duration_ms: int = 1200, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._duration_ms = max(0, duration_ms)
        self._elapsed = 0
        self._paused = False
        self.setWindowFlags(
            Qt.WindowType.SplashScreen
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(560, 300)

        self._rain = MatrixRainWidget(self, opacity=0.28, fps=30, seed=7)
        self._rain.setGeometry(self.rect())
        self._rain.lower()

        content = QWidget(self)
        content.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        content.setStyleSheet(
            f"background: {COLORS['bg_base']}cc; border: 1px solid {COLORS['accent']};"
        )
        content.setGeometry(self.rect())
        layout = QVBoxLayout(content)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._brand = QLabel("KokertechDFS")
        self._brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._brand.setAccessibleName("Application name")
        self._brand.setStyleSheet(
            f"color: {COLORS['accent']}; font-family: {FONT_FAMILY}; "
            f"font-size: {FONT_SIZE_TITLE}px; font-weight: bold; background: transparent;"
        )
        layout.addWidget(self._brand)

        self._subtitle = QLabel("Devices · Forensics · Security")
        self._subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._subtitle.setAccessibleName("Application tagline")
        self._subtitle.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-family: {FONT_FAMILY}; "
            "font-size: 12px; background: transparent;"
        )
        layout.addWidget(self._subtitle)

        self._progress = QLabel("INITIALIZING 0%")
        self._progress.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._progress.setAccessibleName("Startup progress")
        self._progress.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-family: {FONT_FAMILY}; "
            "font-size: 11px; background: transparent;"
        )
        layout.addWidget(self._progress)

        self._supports_opacity = QGuiApplication.platformName() not in {
            "offscreen",
            "minimal",
            "minimalegl",
        }
        self._tick = QTimer(self)
        self._tick.setInterval(40)
        self._tick.timeout.connect(self._advance)
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(180)
        self._fade.setStartValue(1.0)
        self._fade.setEndValue(0.0)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade.finished.connect(self._complete)

    def showEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().showEvent(event)
        self._elapsed = 0
        self._paused = False
        if self._supports_opacity:
            self.setWindowOpacity(1.0)
        self._tick.start()
        self._rain.show()

    def _advance(self) -> None:
        self._elapsed += self._tick.interval()
        progress = min(100, round(self._elapsed * 100 / max(1, self._duration_ms)))
        self._progress.setText(f"INITIALIZING {progress}%")
        if self._elapsed >= self._duration_ms:
            self._tick.stop()
            if self._supports_opacity:
                self._fade.start()
            else:
                self._complete()

    def _complete(self) -> None:
        self._tick.stop()
        self._rain.animation_timer.stop()
        self.hide()
        self.finished.emit()

    def stop(self) -> None:
        """Stop all splash animations during application shutdown."""
        self._tick.stop()
        self._fade.stop()
        self._rain.hide()
        self.hide()

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().changeEvent(event)
        if event.type() == event.Type.ActivationChange:
            # Startup progress must continue even when Windows does not make
            # the splash the active window. Pause only the decorative rain.
            self._paused = not self.isActiveWindow()
            if self._paused:
                self._rain.animation_timer.stop()
            elif self.isVisible():
                self._rain.animation_timer.start()

    def show_main_window(self, window: QWidget) -> None:
        """Reveal the main window after the splash finishes."""
        self.finished.connect(window.show)

    @property
    def rain(self) -> MatrixRainWidget:
        return self._rain

    @property
    def progress_label(self) -> QLabel:
        return self._progress

    @property
    def paused(self) -> bool:
        return self._paused
