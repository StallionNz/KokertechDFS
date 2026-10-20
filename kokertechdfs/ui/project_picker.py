"""Modal project preset picker for the KokertechDFS workspace.

Presents a list of :class:`~kokertechdfs.presets.ProjectPreset`
instances and lets the operator choose one.  The picker is modal and
returns the selected preset without creating cases or mutating state.

Key components:

- :class:`ProjectPicker` — a QDialog with a QListWidget of presets,
a description label, and OK/Cancel buttons.  Emits
``presetSelected(ProjectPreset)`` on acceptance.

The picker is opened by :meth:`~kokertechdfs.ui.main_window.MainWindow.open_project_picker`
(usually via the "New Project" button or Ctrl+N).  After acceptance,
the main window calls :meth:`~kokertechdfs.ui.main_window.MainWindow.switch_project`
to filter the catalog and optionally handle case context.

Usage::

    from kokertechdfs.ui.project_picker import ProjectPicker

    picker = ProjectPicker(current_preset_id="universal", parent=main_window)
    if picker.exec() == QDialog.DialogCode.Accepted:
        preset = picker.selected_preset
        main_window.switch_project(preset)
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from kokertechdfs.presets import PROJECT_PRESETS, ProjectPreset
from kokertechdfs.theme.tokens import COLORS, FONT_SIZE_SM
from kokertechdfs.ui.fade_in_dialog import FadeInDialogMixin


class ProjectPicker(FadeInDialogMixin, QDialog):
    """Choose a project preset without creating or attaching a case."""

    presetSelected = Signal(object)

    def __init__(
        self,
        presets: tuple[ProjectPreset, ...] = PROJECT_PRESETS,
        *,
        current_preset_id: str = "universal",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._presets = tuple(presets)
        self._selected_preset: ProjectPreset | None = None
        self.setWindowTitle("New Project")
        self.setModal(True)
        self.setMinimumWidth(520)
        self._build_ui(current_preset_id)

    def _build_ui(self, current_preset_id: str) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        title = QLabel("Choose a project workspace")
        title.setStyleSheet(f"color: {COLORS['accent']}; font-size: 16px; font-weight: bold;")
        layout.addWidget(title)

        hint = QLabel(
            "Project switching filters the shared catalog. No case is created or selected."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px;")
        layout.addWidget(hint)

        self._list = QListWidget()
        self._list.setObjectName("projectPresetList")
        self._list.currentItemChanged.connect(self._on_current_item)

        self._description = QLabel("")
        self._description.setWordWrap(True)
        self._description.setStyleSheet(
            f"color: {COLORS['text_dim']}; font-size: {FONT_SIZE_SM}px;"
        )
        for preset in self._presets:
            item = QListWidgetItem(f"{preset.name} — {preset.description}")
            item.setData(Qt.ItemDataRole.UserRole, preset)
            item.setToolTip(preset.description)
            self._list.addItem(item)
            if preset.id == current_preset_id:
                self._list.setCurrentItem(item)
        layout.addWidget(self._list, 1)

        layout.addWidget(self._description)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept_selection)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        if self._list.currentItem() is None and self._list.count():
            self._list.setCurrentRow(0)

    def _on_current_item(
        self, current: QListWidgetItem | None, _previous: QListWidgetItem | None
    ) -> None:
        preset = current.data(Qt.ItemDataRole.UserRole) if current else None
        self._selected_preset = preset if isinstance(preset, ProjectPreset) else None
        self._description.setText(
            self._selected_preset.description if self._selected_preset else ""
        )

    def _accept_selection(self) -> None:
        if self._selected_preset is None:
            return
        self.presetSelected.emit(self._selected_preset)
        self.accept()

    @property
    def selected_preset(self) -> ProjectPreset | None:
        return self._selected_preset

    @property
    def preset_list(self) -> QListWidget:
        return self._list

    @property
    def description_label(self) -> QLabel:
        return self._description
