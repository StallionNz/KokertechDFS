"""Read-only case manifest viewer dialog.

Displays case metadata, artifact list, job history, and integrity status
for the currently active case.  The dialog is modal and read-only — it
never mutates case data.

The integrity check hashes every artifact, so it runs on a worker thread:
the dialog is built and shown in a ``checking`` state, and the Integrity tab
fills in when the report arrives.  A manifest that will not parse is shown as
unreadable, never as an empty case.

Key components:

- :class:`ManifestViewerDialog` — the modal QDialog with tabbed sections.

Usage::

    from kokertechdfs.ui.manifest_viewer import ManifestViewerDialog

    dlg = ManifestViewerDialog(case_dir=case_path, parent=main_window)
    dlg.exec()
"""

from __future__ import annotations

import json
import queue
import threading
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QFileDialog,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from kokertechdfs.theme.tokens import COLORS, FONT_SIZE_SM
from kokertechdfs.ui.fade_in_dialog import FadeInDialogMixin

#: Rows the artifact table fills before it asks the operator to filter. The
#: dialog used to build seven ``QTableWidgetItem`` objects per artifact with no
#: ceiling, so a 5,000-artifact case froze the GUI thread before it rendered.
ARTIFACT_ROW_CAP = 500

#: How often the event-loop thread collects a finished integrity report.
_INTEGRITY_DRAIN_MS = 25


def _compute_integrity_report(
    case_dir: Path, results: queue.Queue, cancel: threading.Event
) -> None:
    """Worker body: hash the evidence and report through *results*.

    Deliberately a module function rather than a method: see
    ``ManifestViewerDialog._start_integrity_check`` for why the thread must not
    hold the dialog.
    """
    try:
        from dfs.core.case import case_integrity_report

        report = case_integrity_report(case_dir, cancel=cancel)
    except Exception as exc:
        # The check knows nothing about this case: keep that fact, and the
        # reason, instead of collapsing it into the shape of a clean case.
        results.put(("unavailable", {}, f"{type(exc).__name__}: {exc}"))
    else:
        results.put(("ok", report, ""))


def _verdict_color(verdict: str) -> str:
    """Return a colour for an integrity verdict word."""
    return {
        "verified": COLORS["success"],
        "invalid": COLORS["error"],
        "unverified": COLORS["warning"],
        "empty": COLORS["text_secondary"],
    }.get(verdict, COLORS["text_secondary"])


def _truncate(text: str, max_len: int = 12) -> str:
    """Truncate *text* to *max_len* characters with an ellipsis."""
    if len(text) <= max_len:
        return text
    return text[: max_len - 1] + "\u2026"


def _status_color(status: str) -> str:
    """Return a colour for an integrity status string."""
    return {
        "verified": COLORS["success"],
        "modified": COLORS["warning"],
        "missing": COLORS["error"],
        "unreadable": COLORS["error"],
        "unsupported": COLORS["text_dim"],
        "passed": COLORS["success"],
        "failed": COLORS["error"],
    }.get(status, COLORS["text_secondary"])


class ManifestViewerDialog(FadeInDialogMixin, QDialog):
    """Read-only modal dialog that shows the full case manifest."""

    def __init__(
        self,
        *,
        case_dir: Path,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._case_dir = case_dir
        self._manifest: dict[str, Any] = {}
        self._manifest_error = ""
        self._integrity: dict[str, Any] = {}
        # ``checking`` (the report is being computed), ``ok`` (it was computed),
        # ``unavailable`` (the check raised), ``unreadable`` (the manifest could
        # not be parsed) or ``not_loaded`` (no manifest to check). A failed
        # report used to be an empty dict, which the tab rendered as every
        # count being zero.
        self._integrity_state = "not_loaded"
        self._integrity_error = ""
        self._integrity_results: queue.Queue[tuple[str, dict[str, Any], str]] = queue.Queue()
        self._integrity_thread: threading.Thread | None = None
        self._cancel = threading.Event()
        self._closed = False
        self._drain = QTimer(self)
        self._drain.setInterval(_INTEGRITY_DRAIN_MS)
        self._drain.timeout.connect(self._deliver_integrity)
        self.setWindowTitle("Case Manifest Viewer")
        self.setModal(True)
        self.setMinimumSize(900, 600)
        self._load_manifest()
        self._build_ui()
        if self._integrity_state == "checking":
            self._drain.start()
            self._start_integrity_check()

    # -- Data loading ------------------------------------------------------

    def _load_manifest(self) -> None:
        """Read the manifest; only the file read stays on this thread.

        The integrity report re-hashes every artifact, so it is started on a
        worker in :meth:`_start_integrity_check` once the dialog is built.
        """
        manifest_path = self._case_dir / "case_manifest.json"
        if not manifest_path.is_file():
            self._integrity_state = "not_loaded"
            self._integrity_error = f"no case manifest at {manifest_path}"
            return
        try:
            parsed = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            self._manifest = {}
            self._manifest_error = f"{type(exc).__name__}: {exc}"
            self._integrity_state = "unreadable"
            self._integrity_error = self._manifest_error
            return
        if not isinstance(parsed, dict):
            self._manifest = {}
            self._manifest_error = (
                f"case_manifest.json holds {type(parsed).__name__}, not an object"
            )
            self._integrity_state = "unreadable"
            self._integrity_error = self._manifest_error
            return
        self._manifest = parsed
        self._integrity_state = "checking"

    def _start_integrity_check(self) -> None:
        """Hash the evidence on a worker thread; the dialog is already built.

        The thread is given the case directory and the queue, never ``self``: a
        bound method would keep the dialog alive until the thread's frame is
        torn down, and a dialog whose last reference is dropped on the worker
        thread has its ``QTimer`` destroyed off the GUI thread (Qt then warns
        "Timers cannot be stopped from another thread").
        """
        thread = threading.Thread(
            target=_compute_integrity_report,
            args=(self._case_dir, self._integrity_results, self._cancel),
            name="dfs-manifest-integrity",
            daemon=True,
        )
        self._integrity_thread = thread
        thread.start()

    def _deliver_integrity(self) -> None:
        """Collect a finished report on the event-loop thread."""
        while True:
            try:
                state, report, error = self._integrity_results.get_nowait()
            except queue.Empty:
                return
            if self._closed:
                continue
            self._drain.stop()
            self._integrity_state = state
            self._integrity = report
            self._integrity_error = error
            self._render_integrity_content()

    def stop(self, *, timeout_s: float = 2.0) -> None:
        """Cancel the remaining hashing, stop delivering, and join the worker."""
        self._closed = True
        self._cancel.set()
        self._drain.stop()
        thread = self._integrity_thread
        if thread is not None and thread.is_alive():
            thread.join(timeout_s)

    def done(self, result: int) -> None:
        self.stop()
        super().done(result)

    def closeEvent(self, event) -> None:  # noqa: N802 — Qt's spelling
        self.stop()
        super().closeEvent(event)

    # -- UI ----------------------------------------------------------------

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        # Header
        case_id = self._manifest.get("case_id", "Unknown")
        title = self._manifest.get("title", "")
        header = QLabel(f"{case_id}  \u2014  {title}" if title else case_id)
        header.setStyleSheet(
            f"color: {COLORS['text_primary']}; font-size: 16px; font-weight: bold;"
        )
        header.setAccessibleName("Case identifier")
        layout.addWidget(header)

        # Tabs
        tabs = QTabWidget()
        tabs.setAccessibleName("Manifest sections")
        tabs.addTab(self._build_metadata_tab(), "Metadata")
        tabs.addTab(self._build_artifacts_tab(), "Artifacts")
        tabs.addTab(self._build_jobs_tab(), "Jobs")
        tabs.addTab(self._build_integrity_tab(), "Integrity")
        layout.addWidget(tabs)

        # Bottom buttons
        bottom_layout = QVBoxLayout()

        export_btn = QPushButton("Export Manifest JSON")
        export_btn.setObjectName("exportManifestButton")
        export_btn.setAccessibleName("Export manifest as JSON")
        export_btn.setToolTip("Export the case manifest as a JSON file to the exports folder.")
        export_btn.clicked.connect(self._on_export)
        bottom_layout.addWidget(export_btn)

        close_btn = QPushButton("Close")
        close_btn.setObjectName("closeManifestButton")
        close_btn.setAccessibleName("Close manifest viewer")
        close_btn.clicked.connect(self.accept)
        bottom_layout.addWidget(close_btn)

        layout.addLayout(bottom_layout)

    # -- Metadata tab ------------------------------------------------------

    def _build_metadata_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(6)

        fields = [
            ("Case ID", self._manifest.get("case_id", "")),
            ("Title", self._manifest.get("title", "")),
            ("Examiner", self._manifest.get("examiner", "")),
            ("Notes", self._manifest.get("notes") or ""),
            ("Created", self._manifest.get("created_at_utc", "")),
            ("Updated", self._manifest.get("updated_at_utc", "")),
            ("Workspace", self._manifest.get("workspace_root", "")),
            (
                "Target Serials",
                ", ".join(self._manifest.get("target_serials", [])) or "None",
            ),
            (
                "Artifacts",
                str(len(self._manifest.get("artifacts", []))),
            ),
            (
                "Jobs",
                str(len(self._manifest.get("jobs", []))),
            ),
        ]

        table = QTableWidget(len(fields), 2)
        table.setHorizontalHeaderLabels(["Field", "Value"])
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.verticalHeader().setVisible(False)
        table.setStyleSheet(
            f"QTableWidget {{ background: {COLORS['bg_surface']}; "
            f"color: {COLORS['text_primary']}; gridline-color: {COLORS['border']}; }}"
            f"QHeaderView::section {{ background: {COLORS['bg_elevated']}; "
            f"color: {COLORS['text_secondary']}; border: none; padding: 6px; "
            f"font-weight: bold; font-size: {FONT_SIZE_SM}px; }}"
        )

        for i, (label, value) in enumerate(fields):
            label_item = QTableWidgetItem(label)
            label_item.setFont(
                __import__("PySide6.QtGui", fromlist=["QFont"]).QFont(
                    self.font().family(),
                    self.font().pointSize(),
                    __import__("PySide6.QtGui", fromlist=["QFont"]).QFont.Weight.Bold,
                )
            )
            table.setItem(i, 0, label_item)
            table.setItem(i, 1, QTableWidgetItem(str(value)))

        layout.addWidget(table)
        return widget

    # -- Artifacts tab -----------------------------------------------------

    def _build_artifacts_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(6)

        # Search and filter bar
        filter_bar = QVBoxLayout()

        search_row = QVBoxLayout()
        search_label = QLabel("Search:")
        search_label.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px;"
        )
        search_label.setAccessibleName("Search artifacts")
        search_row.addWidget(search_label)
        self._artifact_search = QLineEdit()
        self._artifact_search.setPlaceholderText("Filter by ID, category, or source\u2026")
        self._artifact_search.setAccessibleName("Artifact search filter")
        self._artifact_search.setAccessibleDescription(
            "Filter artifacts by ID, category, or source command"
        )
        self._artifact_search.setStyleSheet(
            f"background: {COLORS['bg_input']}; color: {COLORS['text_primary']}; "
            f"border: 1px solid {COLORS['border']}; padding: 4px 8px;"
        )
        self._artifact_search.textChanged.connect(self._filter_artifacts)
        search_row.addWidget(self._artifact_search)
        filter_bar.addLayout(search_row)

        cat_row = QVBoxLayout()
        cat_label = QLabel("Category:")
        cat_label.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px;")
        cat_label.setAccessibleName("Filter by category")
        cat_row.addWidget(cat_label)
        self._artifact_category_filter = QComboBox()
        self._artifact_category_filter.setAccessibleName("Category filter")
        self._artifact_category_filter.addItem("All")
        categories = sorted(
            {
                a.get("category", "")
                for a in self._manifest.get("artifacts", [])
                if a.get("category")
            }
        )
        for cat in categories:
            self._artifact_category_filter.addItem(cat)
        self._artifact_category_filter.currentTextChanged.connect(self._filter_artifacts)
        self._artifact_category_filter.setStyleSheet(
            f"background: {COLORS['bg_input']}; color: {COLORS['text_primary']}; "
            f"border: 1px solid {COLORS['border']}; padding: 4px;"
        )
        cat_row.addWidget(self._artifact_category_filter)
        filter_bar.addLayout(cat_row)

        layout.addLayout(filter_bar)

        # Artifact table
        self._artifact_table = QTableWidget()
        self._artifact_table.setColumnCount(7)
        self._artifact_table.setHorizontalHeaderLabels(
            [
                "Artifact ID",
                "Category",
                "Description",
                "Source",
                "Device",
                "SHA-256",
                "Created",
            ]
        )
        header_view = self._artifact_table.horizontalHeader()
        header_view.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header_view.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        self._artifact_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._artifact_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._artifact_table.verticalHeader().setVisible(False)
        self._artifact_table.setAlternatingRowColors(True)
        self._artifact_table.setAccessibleName("Artifact list")
        self._artifact_table.setAccessibleDescription(
            "Table of case artifacts with ID, category, source, device, hash, and creation time."
        )
        self._artifact_table.setStyleSheet(
            f"QTableWidget {{ background: {COLORS['bg_surface']}; "
            f"color: {COLORS['text_primary']}; gridline-color: {COLORS['border']}; }}"
            f"QTableWidget::item:selected {{ background: {COLORS['bg_selected']}; }}"
            f"QHeaderView::section {{ background: {COLORS['bg_elevated']}; "
            f"color: {COLORS['text_secondary']}; border: none; padding: 6px; "
            f"font-weight: bold; font-size: {FONT_SIZE_SM}px; }}"
        )
        self._all_artifacts = self._manifest.get("artifacts", [])
        self._populate_artifacts(self._all_artifacts)
        layout.addWidget(self._artifact_table)

        # Empty-state label (hidden when artifacts exist). An unreadable
        # manifest is not an empty case, so it gets its own wording.
        empty_text = (
            "Manifest unreadable \u2014 artifacts were not loaded."
            if self._integrity_state == "unreadable"
            else "No artifacts in this case."
        )
        self._artifact_empty_label = QLabel(empty_text)
        self._artifact_empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._artifact_empty_label.setStyleSheet(
            f"color: {COLORS['text_dim']}; font-size: {FONT_SIZE_SM}px; padding: 24px;"
        )
        self._artifact_empty_label.setAccessibleName("No artifacts")
        self._artifact_empty_label.setVisible(len(self._all_artifacts) == 0)
        layout.addWidget(self._artifact_empty_label)

        # Count label
        self._artifact_count_label = QLabel()
        self._artifact_count_label.setStyleSheet(
            f"color: {COLORS['text_dim']}; font-size: {FONT_SIZE_SM}px;"
        )
        self._update_artifact_count(len(self._all_artifacts))
        layout.addWidget(self._artifact_count_label)

        return widget

    def _populate_artifacts(self, artifacts: list[dict]) -> None:
        """Fill the artifact table, capped so the dialog stays responsive."""
        shown = artifacts[:ARTIFACT_ROW_CAP]
        self._artifact_table.setRowCount(len(shown))
        for i, art in enumerate(shown):
            self._artifact_table.setItem(i, 0, QTableWidgetItem(art.get("artifact_id", "")))
            self._artifact_table.setItem(i, 1, QTableWidgetItem(art.get("category", "")))
            self._artifact_table.setItem(i, 2, QTableWidgetItem(art.get("description") or ""))
            self._artifact_table.setItem(i, 3, QTableWidgetItem(art.get("source_command", "")))
            self._artifact_table.setItem(i, 4, QTableWidgetItem(art.get("device_serial") or ""))
            sha = art.get("sha256", "")
            self._artifact_table.setItem(i, 5, QTableWidgetItem(_truncate(sha, 16)))
            self._artifact_table.setItem(i, 6, QTableWidgetItem(art.get("created_at_utc", "")[:19]))

    def _filter_artifacts(self) -> None:
        """Apply search and category filter to artifacts."""
        query = self._artifact_search.text().strip().lower()
        category = self._artifact_category_filter.currentText()
        if category == "All":
            category = ""

        filtered = self._all_artifacts
        if category:
            filtered = [a for a in filtered if a.get("category") == category]
        if query:
            filtered = [
                a
                for a in filtered
                if query in (a.get("artifact_id", "")).lower()
                or query in (a.get("category", "")).lower()
                or query in (a.get("source_command", "")).lower()
                or query in (a.get("device_serial") or "").lower()
                or query in (a.get("description") or "").lower()
            ]

        self._populate_artifacts(filtered)
        self._update_artifact_count(len(filtered))

    def _update_artifact_count(self, count: int) -> None:
        total = len(self._all_artifacts)
        shown = min(count, ARTIFACT_ROW_CAP)
        if count == 0 and total == 0:
            self._artifact_count_label.setText("")
            self._artifact_empty_label.setVisible(True)
            self._artifact_table.setVisible(False)
        elif count == 0:
            self._artifact_count_label.setText("No artifacts match the current filter.")
            self._artifact_empty_label.setVisible(False)
            self._artifact_table.setVisible(True)
        else:
            self._artifact_empty_label.setVisible(False)
            self._artifact_table.setVisible(True)
            if shown == total:
                self._artifact_count_label.setText(f"{total} artifact(s)")
            elif shown == count:
                self._artifact_count_label.setText(
                    f"{shown} of {total} artifact(s) \u2014 refine the filter to see the rest"
                )
            else:
                self._artifact_count_label.setText(
                    f"{shown} of {count} matching ({total} total) artifact(s)"
                )

    # -- Jobs tab ----------------------------------------------------------

    def _build_jobs_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(6)

        jobs = self._manifest.get("jobs", [])

        table = QTableWidget()
        table.setColumnCount(6)
        table.setHorizontalHeaderLabels(
            ["Job ID", "Action", "Status", "Device", "Created", "Steps"]
        )
        header_view = table.horizontalHeader()
        header_view.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header_view.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        table.setAlternatingRowColors(True)
        table.setStyleSheet(
            f"QTableWidget {{ background: {COLORS['bg_surface']}; "
            f"color: {COLORS['text_primary']}; gridline-color: {COLORS['border']}; }}"
            f"QTableWidget::item:selected {{ background: {COLORS['bg_selected']}; }}"
            f"QHeaderView::section {{ background: {COLORS['bg_elevated']}; "
            f"color: {COLORS['text_secondary']}; border: none; padding: 6px; "
            f"font-weight: bold; font-size: {FONT_SIZE_SM}px; }}"
        )
        table.setAccessibleName("Job history")
        table.setAccessibleDescription(
            "Table of executed jobs with ID, action, status, device, and creation time."
        )

        table.setRowCount(len(jobs))
        for i, job in enumerate(jobs):
            table.setItem(i, 0, QTableWidgetItem(job.get("job_id", "")))
            table.setItem(i, 1, QTableWidgetItem(job.get("action_id", "")))
            status_item = QTableWidgetItem(job.get("status", ""))
            status_item.setForeground(
                __import__("PySide6.QtGui", fromlist=["QBrush"]).QBrush(
                    __import__("PySide6.QtGui", fromlist=["QColor"]).QColor(
                        _status_color(job.get("status", ""))
                    )
                )
            )
            table.setItem(i, 2, status_item)
            table.setItem(i, 3, QTableWidgetItem(job.get("device_serial") or ""))
            table.setItem(i, 4, QTableWidgetItem(job.get("created_at_utc", "")[:19]))
            steps = job.get("steps", [])
            table.setItem(i, 5, QTableWidgetItem(str(len(steps))))

        layout.addWidget(table)

        # Empty-state label for jobs
        if not jobs:
            empty_label = QLabel("No jobs have been executed in this case.")
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_label.setStyleSheet(
                f"color: {COLORS['text_dim']}; font-size: {FONT_SIZE_SM}px; padding: 24px;"
            )
            empty_label.setAccessibleName("No jobs")
            layout.addWidget(empty_label)

        count_label = QLabel(f"{len(jobs)} job(s)")
        count_label.setStyleSheet(f"color: {COLORS['text_dim']}; font-size: {FONT_SIZE_SM}px;")
        layout.addWidget(count_label)

        return widget

    # -- Integrity tab -----------------------------------------------------

    def _build_integrity_tab(self) -> QWidget:
        widget = QWidget()
        self._integrity_layout = QVBoxLayout(widget)
        self._integrity_layout.setSpacing(6)
        self._render_integrity_content()
        return widget

    def _clear_integrity_layout(self) -> None:
        """Empty the tab before another state is rendered into it."""
        while self._integrity_layout.count():
            item = self._integrity_layout.takeAt(0)
            child = item.widget() if item is not None else None
            if child is not None:
                child.setParent(None)
                child.deleteLater()

    def _render_integrity_content(self) -> None:
        """Render whichever state the report is in."""
        self._clear_integrity_layout()
        if self._integrity_state == "ok":
            self._render_integrity_summary()
        elif self._integrity_state == "checking":
            self._add_integrity_checking_notice()
        else:
            self._add_integrity_state_notice()
        self._integrity_layout.addStretch(1)

    def _render_integrity_summary(self) -> None:
        layout = self._integrity_layout
        summary = self._integrity.get("summary", {})

        custody_verdict = summary.get("custody_chain_status") or (
            self._integrity.get("custody_chain", {})
            .get("verification", {})
            .get("status", "unknown")
        )
        record_verdict = summary.get("case_record_status") or "unknown"
        badge = QLabel(f"Chain of custody: {custody_verdict}    Case record: {record_verdict}")
        badge.setWordWrap(True)
        badge.setStyleSheet(
            f"color: {_verdict_color(record_verdict)}; font-size: {FONT_SIZE_SM}px; "
            f"font-weight: bold; padding: 8px; background: {COLORS['bg_elevated']}; "
            f"border: 1px solid {COLORS['border']};"
        )
        badge.setAccessibleName(
            f"Chain of custody: {custody_verdict}. Case record: {record_verdict}."
        )
        layout.addWidget(badge)

        # Summary section
        summary_fields = [
            ("Verified", str(summary.get("verified_count", 0)), COLORS["success"]),
            ("Modified", str(summary.get("modified_count", 0)), COLORS["warning"]),
            ("Missing", str(summary.get("missing_count", 0)), COLORS["error"]),
            ("Unreadable", str(summary.get("unreadable_count", 0)), COLORS["error"]),
            ("Unsupported", str(summary.get("unsupported_count", 0)), COLORS["text_dim"]),
            ("Total", str(summary.get("artifact_count", 0)), COLORS["text_primary"]),
            (
                "Custody Chain",
                custody_verdict,
                _verdict_color(custody_verdict),
            ),
        ]

        summary_table = QTableWidget(len(summary_fields), 2)
        summary_table.setHorizontalHeaderLabels(["Metric", "Value"])
        summary_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        summary_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        summary_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        summary_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        summary_table.verticalHeader().setVisible(False)
        summary_table.setMaximumHeight(220)
        summary_table.setStyleSheet(
            f"QTableWidget {{ background: {COLORS['bg_surface']}; "
            f"color: {COLORS['text_primary']}; gridline-color: {COLORS['border']}; }}"
            f"QHeaderView::section {{ background: {COLORS['bg_elevated']}; "
            f"color: {COLORS['text_secondary']}; border: none; padding: 6px; "
            f"font-weight: bold; font-size: {FONT_SIZE_SM}px; }}"
        )

        for i, (label, value, color) in enumerate(summary_fields):
            label_item = QTableWidgetItem(label)
            label_item.setFont(
                __import__("PySide6.QtGui", fromlist=["QFont"]).QFont(
                    self.font().family(),
                    self.font().pointSize(),
                    __import__("PySide6.QtGui", fromlist=["QFont"]).QFont.Weight.Bold,
                )
            )
            summary_table.setItem(i, 0, label_item)
            val_item = QTableWidgetItem(value)
            val_item.setForeground(
                __import__("PySide6.QtGui", fromlist=["QBrush"]).QBrush(
                    __import__("PySide6.QtGui", fromlist=["QColor"]).QColor(color)
                )
            )
            summary_table.setItem(i, 1, val_item)

        layout.addWidget(QLabel("Summary"))
        summary_table.setAccessibleDescription(
            "Counts from the integrity check. A zero means this artifact count was "
            "computed to be zero, not that the check was skipped."
        )
        layout.addWidget(summary_table)

        # Advisory
        advisory = self._integrity.get("advisory", "")
        if advisory:
            advisory_label = QLabel(advisory)
            advisory_label.setWordWrap(True)
            advisory_label.setStyleSheet(
                f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px; "
                f"padding: 8px; background: {COLORS['bg_elevated']}; "
                f"border: 1px solid {COLORS['border']};"
            )
            layout.addWidget(advisory_label)

        # Per-artifact integrity table
        integrity_artifacts = self._integrity.get("artifacts", [])
        if integrity_artifacts:
            layout.addWidget(QLabel("Artifact Detail"))

            detail_table = QTableWidget()
            detail_table.setColumnCount(5)
            detail_table.setHorizontalHeaderLabels(
                ["Artifact ID", "Status", "Recorded SHA-256", "Current SHA-256", "Size"]
            )
            header_view = detail_table.horizontalHeader()
            header_view.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            header_view.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
            header_view.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
            header_view.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
            header_view.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
            detail_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            detail_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            detail_table.verticalHeader().setVisible(False)
            detail_table.setAlternatingRowColors(True)
            detail_table.setStyleSheet(
                f"QTableWidget {{ background: {COLORS['bg_surface']}; "
                f"color: {COLORS['text_primary']}; gridline-color: {COLORS['border']}; }}"
                f"QTableWidget::item:selected {{ background: {COLORS['bg_selected']}; }}"
                f"QHeaderView::section {{ background: {COLORS['bg_elevated']}; "
                f"color: {COLORS['text_secondary']}; border: none; padding: 6px; "
                f"font-weight: bold; font-size: {FONT_SIZE_SM}px; }}"
            )

            detail_table.setRowCount(len(integrity_artifacts))
            for i, row in enumerate(integrity_artifacts):
                detail_table.setItem(i, 0, QTableWidgetItem(row.get("artifact_id", "")))
                status_item = QTableWidgetItem(row.get("status", ""))
                status_item.setForeground(
                    __import__("PySide6.QtGui", fromlist=["QBrush"]).QBrush(
                        __import__("PySide6.QtGui", fromlist=["QColor"]).QColor(
                            _status_color(row.get("status", ""))
                        )
                    )
                )
                detail_table.setItem(i, 1, status_item)
                detail_table.setItem(
                    i, 2, QTableWidgetItem(_truncate(row.get("recorded_sha256") or "", 16))
                )
                detail_table.setItem(
                    i, 3, QTableWidgetItem(_truncate(row.get("current_sha256") or "", 16))
                )
                size = row.get("recorded_size_bytes") or row.get("current_size_bytes") or 0
                detail_table.setItem(i, 4, QTableWidgetItem(f"{size:,} bytes"))

            layout.addWidget(detail_table)

    def _add_integrity_checking_notice(self) -> None:
        notice = QLabel(
            "Checking integrity\u2026 the evidence is being hashed on a worker thread, "
            "so this tab fills in when the check finishes."
        )
        notice.setWordWrap(True)
        notice.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px; padding: 24px;"
        )
        notice.setAccessibleName("Integrity check running")
        self._integrity_layout.addWidget(notice)

    def _add_integrity_state_notice(self) -> None:
        """Render "no verdict" instead of a table of zeros.

        An unavailable report is a warning, not an empty result: the numeric
        table is suppressed entirely so nothing can be read as "0 modified"
        when the check never ran. A missing manifest is the plain not-loaded
        state, and a manifest that will not parse says so rather than rendering
        as an empty case.
        """
        if self._integrity_state == "unavailable":
            title = QLabel("Integrity report unavailable")
            title.setStyleSheet(
                f"color: {COLORS['error']}; font-size: {FONT_SIZE_SM}px; font-weight: bold;"
            )
            body = QLabel(
                "The integrity check could not be computed, so this case has no "
                "integrity verdict. This is not a clean result.\n\n"
                f"{self._integrity_error}"
            )
            body.setWordWrap(True)
            body.setStyleSheet(
                f"color: {COLORS['text_primary']}; font-size: {FONT_SIZE_SM}px; "
                f"padding: 8px; background: {COLORS['bg_elevated']}; "
                f"border: 1px solid {COLORS['error']};"
            )
            body.setAccessibleName("Integrity check did not run")
            body.setAccessibleDescription(
                "The case integrity report was not computed. Do not treat the "
                "evidence as verified: neither the artifact counts nor the custody "
                "chain were checked."
            )
            self._integrity_layout.addWidget(title)
            self._integrity_layout.addWidget(body)
        elif self._integrity_state == "unreadable":
            title = QLabel("Manifest unreadable")
            title.setStyleSheet(
                f"color: {COLORS['error']}; font-size: {FONT_SIZE_SM}px; font-weight: bold;"
            )
            body = QLabel(
                "case_manifest.json could not be parsed, so nothing on this page "
                "describes the case. This is not an empty case \u2014 the manifest "
                "is unreadable.\n\n"
                f"{self._manifest_error or self._integrity_error}"
            )
            body.setWordWrap(True)
            body.setStyleSheet(
                f"color: {COLORS['text_primary']}; font-size: {FONT_SIZE_SM}px; "
                f"padding: 8px; background: {COLORS['bg_elevated']}; "
                f"border: 1px solid {COLORS['error']};"
            )
            body.setAccessibleName("Manifest unreadable")
            body.setAccessibleDescription(
                "The case manifest could not be parsed. Do not read this as an empty case."
            )
            self._integrity_layout.addWidget(title)
            self._integrity_layout.addWidget(body)
        else:
            notice = QLabel(
                "Case not loaded: no case_manifest.json was found in this case "
                "directory, so integrity was not computed."
            )
            notice.setWordWrap(True)
            notice.setStyleSheet(
                f"color: {COLORS['text_dim']}; font-size: {FONT_SIZE_SM}px; padding: 24px;"
            )
            notice.setAccessibleName("Case not loaded")
            notice.setAccessibleDescription(
                "No case manifest was found. The integrity of the evidence was not checked."
            )
            self._integrity_layout.addWidget(notice)

    # -- Export ------------------------------------------------------------

    def _on_export(self) -> None:
        """Export the manifest as JSON to the case's exports/ subfolder."""
        default_dir = str(self._case_dir / "exports")
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Manifest",
            f"{default_dir}/manifest.json",
            "JSON Files (*.json)",
        )
        if not path:
            return
        try:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            Path(path).write_text(
                json.dumps(self._manifest, indent=2, default=str),
                encoding="utf-8",
            )
            QMessageBox.information(
                self,
                "Export Complete",
                f"Manifest exported to:\n{path}",
            )
        except OSError as exc:
            QMessageBox.critical(
                self,
                "Export Failed",
                f"Could not write manifest:\n{exc}",
            )
