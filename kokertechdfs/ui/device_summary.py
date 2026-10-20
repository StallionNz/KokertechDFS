"""Summary card for a selected device in the KokertechDFS device panel.

Shows a structured, summary-first view of device information when a
device is selected in the device panel.  Layout (PRD §Device Summary):

    DeviceSummaryCard
    ├── Identity section  (serial, model)
    ├── Status section    (adb state, connection state)
    ├── Details section   (device, transport_id)
    └── [Expand] → raw properties (collapsible)

The card is designed for the device panel dock — compact, terminal-styled,
and readable at a glance.  It does not perform any ADB queries; it only
displays data already collected by the device provider.

Usage::

    from kokertechdfs.ui.device_summary import DeviceSummaryCard

    card = DeviceSummaryCard()
    card.set_device(row)  # DeviceRow from device_panel
    card.clear()
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from kokertechdfs.theme.tokens import COLORS, FONT_FAMILY_MONO, FONT_SIZE_SM

# -----------------------------------------------------------------------
# Field ordering — the canonical display order for device summary fields.
# Fields not present in the DeviceRow are silently skipped.
# -----------------------------------------------------------------------

_SUMMARY_SECTIONS: list[tuple[str, list[tuple[str, str]]]] = [
    (
        "Identity",
        [
            ("serial", "Serial"),
            ("model", "Model"),
        ],
    ),
    (
        "System & OS",
        [
            ("android_version", "Android Ver"),
            ("sdk_api", "SDK API"),
            ("security_patch", "Patch Level"),
        ],
    ),
    (
        "Status & Power",
        [
            ("adb_state", "ADB State"),
            ("state", "State"),
            ("root_status", "Root / SU"),
            ("battery_level", "Battery"),
        ],
    ),
    (
        "Connection",
        [
            ("device", "Device"),
            ("transport_id", "Transport ID"),
        ],
    ),
]


class DeviceSummaryCard(QFrame):
    """Structured device info card shown when a device is selected.

    The card displays fields in a fixed, readable order organized into
    logical sections (Identity, Status, Connection).  An expandable
    "Raw Properties" section shows all remaining key-value pairs.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("deviceSummaryCard")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet(f"""
            QFrame#deviceSummaryCard {{
                background: {COLORS["bg_elevated"]};
                border: 1px solid {COLORS["border"]};
                border-radius: 4px;
                padding: 8px;
            }}
        """)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(8, 8, 8, 8)
        self._layout.setSpacing(6)

        # Section container — populated on set_device()
        self._sections_widget = QWidget()
        self._sections_layout = QVBoxLayout(self._sections_widget)
        self._sections_layout.setContentsMargins(0, 0, 0, 0)
        self._sections_layout.setSpacing(4)
        self._layout.addWidget(self._sections_widget)

        # Expandable raw properties
        self._expand_button = QPushButton("▶  Raw Properties")
        self._expand_button.setCheckable(True)
        self._expand_button.setChecked(False)
        self._expand_button.setStyleSheet(f"""
            QPushButton {{
                color: {COLORS["text_dim"]};
                font-size: {FONT_SIZE_SM}px;
                font-family: {FONT_FAMILY_MONO};
                background: transparent;
                border: none;
                text-align: left;
                padding: 2px 0;
            }}
            QPushButton:hover {{
                color: {COLORS["accent"]};
            }}
        """)
        self._expand_button.toggled.connect(self._toggle_raw)
        self._layout.addWidget(self._expand_button)

        self._raw_widget = QWidget()
        self._raw_layout = QVBoxLayout(self._raw_widget)
        self._raw_layout.setContentsMargins(12, 0, 0, 0)
        self._raw_layout.setSpacing(2)
        self._raw_widget.setVisible(False)
        self._layout.addWidget(self._raw_widget)

        self._layout.addStretch()

        # Track current device for raw property comparison
        self._current_row: Any | None = None
        self._known_keys: set[str] = set()

    def set_device(self, row: Any) -> None:
        """Display structured info for a DeviceRow."""
        self._current_row = row
        self._clear_sections()

        # Build the known keys set from summary sections
        self._known_keys = set()
        for _section_name, fields in _SUMMARY_SECTIONS:
            for key, _label in fields:
                self._known_keys.add(key)

        # Populate summary sections
        for section_name, fields in _SUMMARY_SECTIONS:
            items: list[tuple[str, str]] = []
            for key, label in fields:
                value = getattr(row, key, None)
                if value is not None and value != "":
                    items.append((label, str(value)))
            if items:
                self._add_section(section_name, items)

        # Populate raw properties (all attributes not in summary sections)
        self._clear_raw()
        all_attrs = {
            "serial": getattr(row, "serial", ""),
            "model": getattr(row, "model", ""),
            "adb_state": getattr(row, "adb_state", ""),
            "state": getattr(row, "state", ""),
            "device": getattr(row, "device", ""),
            "transport_id": getattr(row, "transport_id", ""),
        }
        for key, value in all_attrs.items():
            if key not in self._known_keys and value:
                self._add_raw_row(key, str(value))

        has_raw = self._raw_layout.count() > 0
        self._expand_button.setVisible(has_raw)

    def clear(self) -> None:
        """Clear all displayed information."""
        self._current_row = None
        self._clear_sections()
        self._clear_raw()
        self._expand_button.setChecked(False)
        self._expand_button.setVisible(False)

    # -- Internal helpers --------------------------------------------------

    def _clear_sections(self) -> None:
        while self._sections_layout.count():
            item = self._sections_layout.takeAt(0)
            if item is None:  # unreachable while count() is non-zero
                break
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _add_section(self, title: str, items: list[tuple[str, str]]) -> None:
        """Add a titled section with label-value pairs."""
        section = QWidget()
        section_layout = QVBoxLayout(section)
        section_layout.setContentsMargins(0, 0, 0, 0)
        section_layout.setSpacing(2)

        header = QLabel(title.upper())
        header.setStyleSheet(
            f"color: {COLORS['accent']}; font-size: {FONT_SIZE_SM - 1}px; "
            f"font-weight: bold; font-family: {FONT_FAMILY_MONO};"
        )
        section_layout.addWidget(header)

        for label, value in items:
            row_widget = QHBoxLayout()
            row_widget.setContentsMargins(8, 0, 0, 0)
            row_widget.setSpacing(8)

            lbl = QLabel(f"{label}:")
            lbl.setStyleSheet(
                f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px; "
                f"font-family: {FONT_FAMILY_MONO};"
            )
            lbl.setFixedWidth(100)
            row_widget.addWidget(lbl)

            val = QLabel(value)
            val.setStyleSheet(
                f"color: {COLORS['text_primary']}; font-size: {FONT_SIZE_SM}px; "
                f"font-family: {FONT_FAMILY_MONO};"
            )
            val.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            row_widget.addWidget(val, 1)

            section_layout.addLayout(row_widget)

        self._sections_layout.addWidget(section)

    def _clear_raw(self) -> None:
        while self._raw_layout.count():
            item = self._raw_layout.takeAt(0)
            if item is None:  # unreachable while count() is non-zero
                break
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _add_raw_row(self, key: str, value: str) -> None:
        row_widget = QHBoxLayout()
        row_widget.setContentsMargins(0, 0, 0, 0)
        row_widget.setSpacing(8)

        k = QLabel(f"{key}:")
        k.setStyleSheet(
            f"color: {COLORS['text_dim']}; font-size: {FONT_SIZE_SM - 1}px; "
            f"font-family: {FONT_FAMILY_MONO};"
        )
        k.setFixedWidth(100)
        row_widget.addWidget(k)

        v = QLabel(value)
        v.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM - 1}px; "
            f"font-family: {FONT_FAMILY_MONO};"
        )
        v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        row_widget.addWidget(v, 1)

        self._raw_layout.addLayout(row_widget)

    def _toggle_raw(self, checked: bool) -> None:
        self._raw_widget.setVisible(checked)
        self._expand_button.setText("▼  Raw Properties" if checked else "▶  Raw Properties")
