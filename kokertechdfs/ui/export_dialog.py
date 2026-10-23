"""Export dialogs for the KokertechDFS GUI.

Provides two modal dialogs:

- :class:`ExportFormatDialog` — single-file export with format selector
  (JSON/HTML/PDF), output path preview, and Export/Cancel buttons.

- :class:`BundleExportDialog` — filtered bundle export with category,
  device, and source-command filters.  Only available when a case is
  active.

Usage::

    from kokertechdfs.ui.export_dialog import ExportFormatDialog, BundleExportDialog

    # Single-file export:
    dlg = ExportFormatDialog(filename_stem="core", parent=main_window)
    if dlg.exec() == QDialog.Accepted:
        format_name, output_path = dlg.selection()

    # Bundle export:
    dlg = BundleExportDialog(
        case_dir="/path/to/case",
        available_categories=["credentials", "device", "network"],
        available_devices=["emulator-5554"],
        parent=main_window,
    )
    if dlg.exec() == QDialog.Accepted:
        filters = dlg.selection()  # dict with categories, devices, etc.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from kokertechdfs.theme.tokens import COLORS, FONT_FAMILY_MONO, FONT_SIZE_SM
from kokertechdfs.ui.fade_in_dialog import FadeInDialogMixin

_MONO = f"font-family: {FONT_FAMILY_MONO};"


class ExportFormatDialog(FadeInDialogMixin, QDialog):
    """Modal dialog for selecting export format and output path.

    Shows a format dropdown (JSON/HTML/PDF), a read-only output path
    preview that updates when the format changes, and Export/Cancel
    buttons.

    Args:
        filename_stem: Base filename for the export (e.g. module ID).
        case_dir: Active case directory (for path preview).  None for
            standalone exports.
        default_format: Pre-selected format (``"json"``, ``"html"``,
            or ``"pdf"``).
        parent: Parent widget.
    """

    def __init__(
        self,
        filename_stem: str = "result",
        case_dir: str | Path | None = None,
        default_format: str = "json",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._filename_stem = filename_stem
        self._case_dir = Path(case_dir) if case_dir else None
        self._format = default_format
        self.setWindowTitle("Export Result")
        self.setMinimumSize(480, 200)
        self.resize(520, 220)
        self._build_ui()
        self._update_preview()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(12)
        root.setContentsMargins(20, 20, 20, 20)

        # Format selector
        fmt_row = QHBoxLayout()
        fmt_label = QLabel("Format:")
        fmt_label.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: {FONT_SIZE_SM}px; {_MONO}"
        )
        fmt_label.setToolTip("Choose the export format for the action result")
        fmt_label.setAccessibleName("Export format")
        fmt_row.addWidget(fmt_label)
        self._format_combo = QComboBox()
        self._format_combo.addItems(["JSON", "HTML", "PDF"])
        self._format_combo.setCurrentText(self._format.upper())
        self._format_combo.setAccessibleName("Export format selector")
        self._format_combo.setAccessibleDescription(
            "Choose the export format for the action result"
        )
        self._format_combo.setToolTip(
            "JSON: structured data file\n"
            "HTML: formatted report with styling\n"
            "PDF: printable document (uses HTML backend)"
        )
        self._format_combo.currentTextChanged.connect(self._on_format_changed)
        fmt_row.addWidget(self._format_combo, 1)
        root.addLayout(fmt_row)

        # Output path preview
        path_label = QLabel("Output path:")
        path_label.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: {FONT_SIZE_SM}px; {_MONO}"
        )
        path_label.setToolTip("Full path where the exported file will be saved")
        path_label.setAccessibleName("Export output path")
        root.addWidget(path_label)
        self._path_edit = QLineEdit()
        self._path_edit.setReadOnly(True)
        self._path_edit.setAccessibleName("Export output path preview")
        self._path_edit.setAccessibleDescription("The export file will be written to this path.")
        self._path_edit.setToolTip(
            "The export file will be written to this path. A timestamp suffix prevents overwrites."
        )
        self._path_edit.setStyleSheet(
            f"color: {COLORS['text_dim']}; font-size: {FONT_SIZE_SM}px; "
            f"{_MONO} background: {COLORS['bg_surface']}; border: 1px solid {COLORS['border']}; "
            f"padding: 6px;"
        )
        root.addWidget(self._path_edit)

        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        export_btn = buttons.button(QDialogButtonBox.StandardButton.Ok)
        export_btn.setText("Export")
        export_btn.setDefault(True)
        export_btn.setAccessibleName("Export file")
        cancel_btn = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        cancel_btn.setAccessibleName("Cancel export")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _on_format_changed(self, text: str) -> None:
        self._format = text.lower()
        self._update_preview()

    def _update_preview(self) -> None:
        from kokertechdfs.exports import default_export_dir

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        stem = self._filename_stem.replace(" ", "_")
        filename = f"{stem}_{stamp}.{self._format}"
        if self._case_dir is not None:
            directory = self._case_dir / "exports"
        else:
            directory = default_export_dir()
        self._path_edit.setText(str(directory / filename))

    def selection(self) -> tuple[str, str]:
        """Return ``(format_name, output_path)`` after accept.

        Deliberately not ``result()``: ``QDialog.result()`` returns the dialog
        code and the callers here want the chosen settings, so overriding it
        returned a tuple where Qt's signature promises an ``int``.
        """
        return self._format, self._path_edit.text()


class BundleExportDialog(FadeInDialogMixin, QDialog):
    """Modal dialog for filtered case bundle export.

    Shows filter controls for categories, devices, and source commands.
    Only available when a case is active.

    Args:
        case_dir: Active case directory (required).
        available_categories: List of category names found in the case manifest.
        available_devices: List of device serials found in the case manifest.
        available_commands: List of source commands found in the case manifest.
        filters_error: The manifest could not be read. An empty filter list would
            otherwise read as "all", so the dialog warns and refuses to export
            until the operator acknowledges that every artifact is included.
        parent: Parent widget.
    """

    def __init__(
        self,
        case_dir: str | Path,
        *,
        available_categories: list[str] | None = None,
        available_devices: list[str] | None = None,
        available_commands: list[str] | None = None,
        filters_error: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._case_dir = Path(case_dir)
        self._available_categories = available_categories or []
        self._available_devices = available_devices or []
        self._available_commands = available_commands or []
        self._filters_error = filters_error
        self._filters_acknowledged: QPushButton | None = None
        self._export_button: QPushButton | None = None
        self.setWindowTitle("Export Case Bundle")
        self.setMinimumSize(520, 400)
        self.resize(560, 440)
        self._build_ui()

    _GROUP_BOX_STYLE = (
        f"QGroupBox {{ color: {COLORS['text_primary']}; font-size: {FONT_SIZE_SM}px; "
        f"{_MONO} border: 1px solid {COLORS['border']}; border-radius: 4px; "
        f"margin-top: 8px; padding-top: 16px; }} "
        f"QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; }}"
    )

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(12)
        root.setContentsMargins(20, 20, 20, 20)

        # Case info
        case_label = QLabel(f"Case: {self._case_dir.name}")
        case_label.setStyleSheet(
            f"color: {COLORS['accent']}; font-size: 14px; font-weight: bold; {_MONO}"
        )
        case_label.setAccessibleName("Case name")
        root.addWidget(case_label)

        # A failed manifest load leaves every filter list empty, and both this
        # dialog and ``export_case_bundle`` read an empty list as "all". Say so,
        # and make the operator acknowledge it before Export becomes available.
        if self._filters_error:
            warning = QLabel(
                "Filter source unavailable: the case manifest could not be read, so "
                "no category, device or source-command filters can be offered.\n"
                "Export will include EVERY artifact in the case.\n\n"
                f"{self._filters_error}"
            )
            warning.setWordWrap(True)
            warning.setStyleSheet(
                f"color: {COLORS['warning']}; font-size: {FONT_SIZE_SM}px; {_MONO}"
            )
            warning.setAccessibleName("Filter source unavailable")
            warning.setAccessibleDescription(
                "The case manifest could not be read. A bundle exported from this dialog "
                "includes every artifact in the case, not a filtered selection."
            )
            root.addWidget(warning)

            self._filters_acknowledged = QPushButton("I understand: export everything: OFF")
            self._filters_acknowledged.setCheckable(True)
            self._filters_acknowledged.setAccessibleName("Export everything acknowledgement")
            self._filters_acknowledged.setAccessibleDescription(
                "Toggle to allow an unfiltered bundle export; every artifact in the case "
                "will be included"
            )
            self._filters_acknowledged.toggled.connect(self._on_filters_acknowledged_toggled)
            root.addWidget(self._filters_acknowledged)

        # Categories filter
        if self._available_categories:
            cat_group = QGroupBox("Categories (empty = all)")
            cat_group.setStyleSheet(self._GROUP_BOX_STYLE)
            cat_group.setAccessibleName("Category filter")
            cat_layout = QVBoxLayout(cat_group)
            self._category_list = QListWidget()
            self._category_list.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
            self._category_list.setAccessibleName("Categories")
            for cat in sorted(self._available_categories):
                self._category_list.addItem(QListWidgetItem(cat))
            cat_layout.addWidget(self._category_list)
            root.addWidget(cat_group, 1)
        else:
            self._category_list = None

        # Devices filter
        if self._available_devices:
            dev_group = QGroupBox("Devices (empty = all)")
            dev_group.setStyleSheet(self._GROUP_BOX_STYLE)
            dev_group.setAccessibleName("Device filter")
            dev_layout = QVBoxLayout(dev_group)
            self._device_list = QListWidget()
            self._device_list.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
            self._device_list.setAccessibleName("Devices")
            for dev in sorted(self._available_devices):
                self._device_list.addItem(QListWidgetItem(dev))
            dev_layout.addWidget(self._device_list)
            root.addWidget(dev_group, 1)
        else:
            self._device_list = None

        # Source commands filter
        if self._available_commands:
            cmd_group = QGroupBox("Source commands (empty = all)")
            cmd_group.setStyleSheet(self._GROUP_BOX_STYLE)
            cmd_group.setAccessibleName("Source command filter")
            cmd_layout = QVBoxLayout(cmd_group)
            self._command_list = QListWidget()
            self._command_list.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
            self._command_list.setAccessibleName("Source commands")
            for cmd in sorted(self._available_commands):
                self._command_list.addItem(QListWidgetItem(cmd))
            cmd_layout.addWidget(self._command_list)
            root.addWidget(cmd_group, 1)
        else:
            self._command_list = None

        # Include registered artifacts checkbox
        self._include_artifacts = QPushButton("Include registered artifacts: OFF")
        self._include_artifacts.setCheckable(True)
        self._include_artifacts.setAccessibleName("Include registered artifacts")
        self._include_artifacts.setAccessibleDescription(
            "Toggle to include registered artifacts in the bundle export"
        )
        self._include_artifacts.toggled.connect(self._on_artifacts_toggled)
        root.addWidget(self._include_artifacts)

        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        export_btn = buttons.button(QDialogButtonBox.StandardButton.Ok)
        export_btn.setText("Export Bundle")
        export_btn.setDefault(True)
        export_btn.setAccessibleName("Export bundle")
        self._export_button = export_btn
        if self._filters_error:
            # The dialog cannot scope the bundle, so it refuses until the
            # operator has said they understand the export is unfiltered.
            export_btn.setEnabled(False)
            export_btn.setToolTip("Blocked until the unfiltered export is acknowledged")
        cancel_btn = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        cancel_btn.setAccessibleName("Cancel bundle export")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _on_artifacts_toggled(self, checked: bool) -> None:
        self._include_artifacts.setText(
            f"Include registered artifacts: {'ON' if checked else 'OFF'}"
        )

    def _on_filters_acknowledged_toggled(self, checked: bool) -> None:
        """Enable Export only after the operator accepts an unfiltered bundle."""
        if self._filters_acknowledged is not None:
            self._filters_acknowledged.setText(
                f"I understand: export everything: {'ON' if checked else 'OFF'}"
            )
        if self._export_button is not None:
            self._export_button.setEnabled(checked)

    def selection(self) -> dict[str, Any]:
        """Return filter dict for ``export_case_bundle()``.

        Deliberately not ``result()``; see :meth:`ExportFormatDialog.selection`.
        """
        categories = None
        if self._category_list is not None:
            selected = [item.text() for item in self._category_list.selectedItems()]
            if selected:
                categories = selected

        devices = None
        if self._device_list is not None:
            selected = [item.text() for item in self._device_list.selectedItems()]
            if selected:
                devices = selected

        commands = None
        if self._command_list is not None:
            selected = [item.text() for item in self._command_list.selectedItems()]
            if selected:
                commands = selected

        selection: dict[str, Any] = {
            "categories": categories,
            "device_serials": devices,
            "source_commands": commands,
            "include_registered_artifacts": self._include_artifacts.isChecked(),
        }
        if self._filters_error:
            selection["filters_unavailable"] = bool(
                self._filters_acknowledged is not None and self._filters_acknowledged.isChecked()
            )
        return selection
