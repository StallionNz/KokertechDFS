"""Settings dialog for session-scoped application preferences."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from kokertechdfs.theme.tokens import COLORS, FONT_SIZE_SM, get_current_theme
from kokertechdfs.ui.fade_in_dialog import FadeInDialogMixin


class SettingsDialog(FadeInDialogMixin, QDialog):
    """Edit settings that are intentionally scoped to the current session."""

    advancedModeRequested = Signal(bool)
    themeChanged = Signal(str)
    zoomChanged = Signal(float)

    def __init__(
        self,
        *,
        advanced_mode: bool = False,
        current_theme: str | None = None,
        current_zoom: float = 1.0,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setModal(True)
        self.setMinimumWidth(500)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        title = QLabel("Application Settings")
        title.setStyleSheet(f"color: {COLORS['accent']}; font-size: 16px; font-weight: bold;")
        layout.addWidget(title)

        # ── Visual Theme Section ──────────────────────────────
        theme_header = QLabel("Appearance & Theme")
        theme_header.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: {FONT_SIZE_SM}px; font-weight: bold;"
        )
        layout.addWidget(theme_header)

        theme_row = QHBoxLayout()
        theme_label = QLabel("Visual Palette:")
        theme_label.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px;"
        )
        theme_row.addWidget(theme_label)

        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Matrix Terminal", "matrix")
        self.theme_combo.addItem("Forensic Slate", "slate")
        self.theme_combo.addItem("Courtroom Light", "courtroom_light")
        active_theme = current_theme or get_current_theme()
        index = self.theme_combo.findData(active_theme)
        if index >= 0:
            self.theme_combo.setCurrentIndex(index)
        theme_row.addWidget(self.theme_combo, 1)
        layout.addLayout(theme_row)

        # ── UI Zoom / Display Scaling ─────────────────────────
        zoom_row = QHBoxLayout()
        zoom_label = QLabel("Display Scaling:")
        zoom_label.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px;")
        zoom_row.addWidget(zoom_label)

        self.zoom_combo = QComboBox()
        self.zoom_combo.addItem("100% (Standard)", 1.0)
        self.zoom_combo.addItem("110% (Comfortable)", 1.1)
        self.zoom_combo.addItem("125% (Large / 2K)", 1.25)
        self.zoom_combo.addItem("150% (High-DPI / 4K)", 1.5)
        zoom_idx = self.zoom_combo.findData(current_zoom)
        if zoom_idx >= 0:
            self.zoom_combo.setCurrentIndex(zoom_idx)
        zoom_row.addWidget(self.zoom_combo, 1)
        layout.addLayout(zoom_row)

        # ── Advanced Mode Section ─────────────────────────────
        adv_header = QLabel("Investigative Modes")
        adv_header.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: {FONT_SIZE_SM}px; font-weight: bold; padding-top: 6px;"
        )
        layout.addWidget(adv_header)

        description = QLabel(
            "Advanced Mode reveals internal catalog actions. It resets when the application closes "
            "and does not bypass action-level safety checks."
        )
        description.setWordWrap(True)
        description.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px;"
        )
        layout.addWidget(description)

        self.advanced_checkbox = QCheckBox("Enable Advanced Mode")
        self.advanced_checkbox.setObjectName("advancedModeCheckBox")
        self.advanced_checkbox.setAccessibleName("Enable Advanced Mode for this session")
        self.advanced_checkbox.setChecked(advanced_mode)
        self.advanced_checkbox.setToolTip(
            "Reveal hidden/internal catalog actions for this session only"
        )
        layout.addWidget(self.advanced_checkbox)

        # ── Buttons ───────────────────────────────────────────
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.setAccessibleName("Settings actions")
        buttons.button(QDialogButtonBox.StandardButton.Ok).setAccessibleName("Apply settings")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setAccessibleName("Cancel settings")
        buttons.accepted.connect(self._accept_settings)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _accept_settings(self) -> None:
        """Apply the requested settings through the owning MainWindow."""
        selected_theme = str(self.theme_combo.currentData())
        selected_zoom = float(self.zoom_combo.currentData() or 1.0)
        self.themeChanged.emit(selected_theme)
        self.zoomChanged.emit(selected_zoom)
        self.advancedModeRequested.emit(self.advanced_checkbox.isChecked())
        self.accept()
