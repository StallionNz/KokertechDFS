"""Modal case-browser dialog for browsing, switching, and creating cases.

The case browser scans the default case root directory
(``~/Documents/KokertechDFS/cases/``) each time it opens, displaying all
existing case workspaces in a table.  From here the operator can:

- **Select** an existing case (double-click or "Select" button) to
  switch the main window to that case.
- **Create** a new case and immediately switch to it.
- **Refresh** the list to re-scan the directory.

If module windows are open when a switch is requested, a dirty-check
prompt asks whether to close them first.

Key components:

- :class:`CaseBrowserDialog` — the modal QDialog.

Usage::

    from kokertechdfs.ui.case_browser import CaseBrowserDialog

    dlg = CaseBrowserDialog(case_root=case_root, parent=main_window)
    if dlg.exec() == QDialog.DialogCode.Accepted:
        selected = dlg.selected_case  # ActiveCase or None
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from kokertechdfs.theme.tokens import COLORS, FONT_SIZE_SM
from kokertechdfs.ui.case_context_dialog import ActiveCase
from kokertechdfs.ui.fade_in_dialog import FadeInDialogMixin


@dataclass(frozen=True)
class CaseRow:
    """Lightweight row model for a single case directory."""

    case_id: str
    title: str
    examiner: str
    created_at: str
    artifact_count: int
    case_dir: Path


class CaseBrowserDialog(FadeInDialogMixin, QDialog):
    """Modal dialog listing all cases under the case root directory.

    Emits :attr:`caseSelected` when the operator picks a case.
    Does not perform any case switching — that is the caller's job.
    """

    caseSelected = Signal(object)  # ActiveCase

    def __init__(
        self,
        *,
        case_root: Path | None = None,
        parent: QWidget | None = None,
        folder_browse: bool = False,
    ) -> None:
        super().__init__(parent)
        self._case_root = case_root or Path.home() / "Documents" / "KokertechDFS" / "cases"
        self._rows: list[CaseRow] = []
        self._selected_case: ActiveCase | None = None
        self._create_new = False
        self._folder_browse = folder_browse
        self._browsed_dir: Path | None = None
        self.setWindowTitle("Case Browser" if not folder_browse else "Select Case Directory")
        self.setModal(True)
        self.setMinimumSize(680, 420)
        self._build_ui()
        self.refresh()

    # -- Public API --------------------------------------------------------

    @property
    def selected_case(self) -> ActiveCase | None:
        """Return the case selected by the operator, or ``None``."""
        return self._selected_case

    @property
    def create_new_requested(self) -> bool:
        """Return whether the operator requested creation of a new case."""
        return self._create_new

    @property
    def browsed_dir(self) -> Path | None:
        """Return the folder picked via the Browse folders button, if any."""
        return self._browsed_dir

    def refresh(self) -> None:
        """Re-scan the case root and repopulate the table."""
        self._rows = self._scan_cases()
        self._populate_table()

    # -- UI ----------------------------------------------------------------

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        header = QHBoxLayout()
        title_label = QLabel("Existing Cases")
        title_label.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 16px; font-weight: bold;"
        )
        header.addWidget(title_label)
        header.addStretch()

        refresh_btn = QPushButton("Refresh")
        refresh_btn.setObjectName("refreshButton")
        refresh_btn.setAccessibleName("Refresh case list")
        refresh_btn.setToolTip("Re-scan the case workspace for existing cases.")
        refresh_btn.clicked.connect(self.refresh)
        header.addWidget(refresh_btn)

        new_btn = QPushButton("+ New Case")
        new_btn.setObjectName("newCaseButton")
        new_btn.setAccessibleName("Create a new case")
        new_btn.setStyleSheet(
            f"background-color: {COLORS['accent']}; color: {COLORS['text_on_accent']}; "
            f"font-weight: bold; padding: 6px 16px;"
        )
        new_btn.clicked.connect(self._on_new_case)
        if self._folder_browse:
            # In folder-browse mode (used by the case_dir field) the
            # dialog only picks a directory; creating a case is the
            # caller's job, so hide the New Case shortcut.
            new_btn.hide()
        header.addWidget(new_btn)

        layout.addLayout(header)

        # Empty state label (hidden when cases exist)
        self._empty_label = QLabel("No cases found. Create your first case to begin.")
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_label.setStyleSheet(
            f"color: {COLORS['text_dim']}; font-size: {FONT_SIZE_SM}px; padding: 40px;"
        )
        layout.addWidget(self._empty_label)

        # Table
        self._table = QTableWidget()
        self._table.setColumnCount(4)
        self._table.setHorizontalHeaderLabels(["Case ID", "Title", "Examiner", "Created"])
        header_view = self._table.horizontalHeader()
        header_view.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header_view.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self._table.setAccessibleName("Existing case workspaces")
        self._table.setToolTip("Select a case to open it, or double-click a row.")
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.setAlternatingRowColors(True)
        self._table.setStyleSheet(
            f"QTableWidget {{ background: {COLORS['bg_surface']}; "
            f"color: {COLORS['text_primary']}; gridline-color: {COLORS['border']}; }}"
            f"QTableWidget::item:selected {{ background: {COLORS['bg_selected']}; }}"
            f"QHeaderView::section {{ background: {COLORS['bg_elevated']}; "
            f"color: {COLORS['text_secondary']}; border: none; padding: 6px; "
            f"font-weight: bold; font-size: {FONT_SIZE_SM}px; }}"
        )
        self._table.doubleClicked.connect(self._on_select)
        layout.addWidget(self._table)

        # Bottom buttons
        bottom = QHBoxLayout()
        bottom.addStretch()

        if self._folder_browse:
            browse_btn = QPushButton("Browse folders\u2026")
            browse_btn.setObjectName("browseFoldersButton")
            browse_btn.setAccessibleName("Browse folders")
            browse_btn.setToolTip(
                "Pick any folder on disk as the case directory (not just existing cases)."
            )
            browse_btn.clicked.connect(self._on_browse_folders)
            bottom.addWidget(browse_btn)

        self._select_btn = QPushButton("Select")
        self._select_btn.setObjectName("selectCaseButton")
        self._select_btn.setAccessibleName("Open selected case")
        self._select_btn.setEnabled(False)
        self._select_btn.clicked.connect(self._on_select)
        bottom.addWidget(self._select_btn)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("cancelCaseButton")
        cancel_btn.setAccessibleName("Cancel case selection")
        cancel_btn.clicked.connect(self.reject)
        bottom.addWidget(cancel_btn)

        layout.addLayout(bottom)

    def _populate_table(self) -> None:
        """Fill the table from ``self._rows``."""
        has_cases = len(self._rows) > 0
        self._empty_label.setVisible(not has_cases)
        self._table.setVisible(has_cases)

        self._table.setRowCount(len(self._rows))
        for i, row in enumerate(self._rows):
            self._table.setItem(i, 0, QTableWidgetItem(row.case_id))
            self._table.setItem(i, 1, QTableWidgetItem(row.title))
            self._table.setItem(i, 2, QTableWidgetItem(row.examiner))
            self._table.setItem(i, 3, QTableWidgetItem(row.created_at))

        self._table.selectionModel().selectionChanged.connect(self._on_row_changed)

    def _on_row_changed(self) -> None:
        """Enable/disable the Select button based on selection."""
        selected = self._table.selectionModel().selectedRows()
        self._select_btn.setEnabled(len(selected) > 0)

    def _on_select(self) -> None:
        """Emit the selected case and accept."""
        rows = self._table.selectionModel().selectedRows()
        if not rows:
            return
        row_idx = rows[0].row()
        case_row = self._rows[row_idx]
        self._selected_case = ActiveCase(
            case_id=case_row.case_id,
            label=case_row.title,
            case_dir=case_row.case_dir,
        )
        self.caseSelected.emit(self._selected_case)
        self.accept()

    def _on_new_case(self) -> None:
        """Close the browser so the caller can create a new case."""
        # Signal the caller to create a new case by setting a sentinel
        self._selected_case = None
        # Accept with a special result code indicating "create new"
        self._create_new = True
        self.accept()

    def _on_browse_folders(self) -> None:
        """Pick an arbitrary folder and accept with it as the browsed dir."""
        start_dir = self._case_root if self._case_root.is_dir() else str(Path.home())
        selected = QFileDialog.getExistingDirectory(self, "Select case directory", str(start_dir))
        if selected:
            self._browsed_dir = Path(selected)
            self._selected_case = None
            self.accept()

    # -- Scanning ----------------------------------------------------------

    def _scan_cases(self) -> list[CaseRow]:
        """Scan the case root directory for valid case workspaces."""
        if not self._case_root.is_dir():
            return []

        rows: list[CaseRow] = []
        for child in sorted(self._case_root.iterdir(), reverse=True):
            if not child.is_dir():
                continue
            manifest_path = child / "case_manifest.json"
            if not manifest_path.is_file():
                continue
            try:
                manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            case_id = manifest_data.get("case_id", child.name)
            title = manifest_data.get("title", "")
            examiner = manifest_data.get("examiner", "")
            created = manifest_data.get("created_at_utc", "")
            artifacts = manifest_data.get("artifacts", [])
            rows.append(
                CaseRow(
                    case_id=case_id,
                    title=title,
                    examiner=examiner,
                    created_at=created[:10] if created else "",
                    artifact_count=len(artifacts),
                    case_dir=child,
                )
            )
        return rows

    def accept(self) -> None:
        """Override accept to check for create-new sentinel."""
        super().accept()
