"""Prompted case-context choice for entering a project preset.

When the operator switches to a non-universal project preset, this
dialog asks how to handle case context:

- **Reuse active case** — keep the current case attached.
- **Create new case** — create a fresh case workspace on disk.
- **Continue without a case** — clear case context.

Key components:

- :class:`CaseContextChoice` — enum of the three choices.

- :class:`ActiveCase` — frozen dataclass holding the case id,
label, and directory path.

- :class:`CaseContextDialog` — the modal QDialog.  It only returns
a choice; it never creates, selects, or mutates a case.

The dialog is shown by :meth:`~kokertechdfs.ui.main_window.MainWindow.switch_project`
when ``case_choice`` is not provided.

Usage::

    from kokertechdfs.ui.case_context_dialog import CaseContextDialog, ActiveCase

    case = ActiveCase(case_id="CASE-001", label="My Case", case_dir=Path("..."))
    dialog = CaseContextDialog(preset, active_case=case, parent=main_window)
    if dialog.exec() == QDialog.DialogCode.Accepted:
        print(dialog.choice)  # CaseContextChoice.REUSE / CREATE / NEUTRAL
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from kokertechdfs.presets import ProjectPreset
from kokertechdfs.theme.tokens import COLORS, FONT_SIZE_SM
from kokertechdfs.ui.fade_in_dialog import FadeInDialogMixin


class CaseContextChoice(StrEnum):
    """Explicit case transition selected by the operator."""

    REUSE = "reuse"
    CREATE = "create"
    NEUTRAL = "neutral"


@dataclass(frozen=True)
class ActiveCase:
    """Display metadata for the currently active case."""

    case_id: str
    label: str = ""
    case_dir: Path | None = None

    @property
    def display_label(self) -> str:
        return self.label.strip() or self.case_id


class CaseContextDialog(FadeInDialogMixin, QDialog):
    """Choose how a preset workspace should handle case context.

    The dialog only returns a choice. It never creates, selects, or mutates a
    case and never performs device operations.
    """

    choiceSelected = Signal(str)

    def __init__(
        self,
        preset: ProjectPreset,
        active_case: ActiveCase | None = None,
        *,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.preset = preset
        self.active_case = active_case
        self._choice: CaseContextChoice | None = None
        self.setWindowTitle("Project case")
        self.setModal(True)
        self.setMinimumWidth(520)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        opening = QLabel(f'Opening "{self.preset.name}" workspace.')
        opening.setObjectName("openingLabel")
        layout.addWidget(opening)

        if self.active_case is not None:
            case_text = QLabel(
                f"Active case: {self.active_case.case_id} — {self.active_case.display_label}"
            )
        else:
            case_text = QLabel("No active case is selected.")
        case_text.setObjectName("caseSummaryLabel")
        case_text.setStyleSheet(f"color: {COLORS['text_secondary']};")
        layout.addWidget(case_text)

        prompt = QLabel("Choose how to proceed:")
        prompt.setStyleSheet(f"color: {COLORS['text_dim']}; font-size: {FONT_SIZE_SM}px;")
        layout.addWidget(prompt)

        buttons = QHBoxLayout()
        if self.active_case is not None:
            reuse = QPushButton("Reuse active case")
            reuse.setObjectName("reuseCaseButton")
            reuse.clicked.connect(lambda: self._accept(CaseContextChoice.REUSE))
            buttons.addWidget(reuse)

        create = QPushButton("Create new case")
        create.setObjectName("createCaseButton")
        create.clicked.connect(lambda: self._accept(CaseContextChoice.CREATE))
        buttons.addWidget(create)

        neutral = QPushButton("Continue without a case")
        neutral.setObjectName("neutralCaseButton")
        neutral.clicked.connect(lambda: self._accept(CaseContextChoice.NEUTRAL))
        buttons.addWidget(neutral)
        layout.addLayout(buttons)

        cancel = QPushButton("Cancel")
        cancel.setObjectName("cancelCaseButton")
        cancel.clicked.connect(self.reject)
        layout.addWidget(cancel)

    def _accept(self, choice: CaseContextChoice) -> None:
        self._choice = choice
        self.choiceSelected.emit(choice.value)
        self.accept()

    @property
    def choice(self) -> CaseContextChoice | None:
        return self._choice
