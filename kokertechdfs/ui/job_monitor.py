"""Central background job monitor and execution task manager.

Displays all asynchronous tasks running across modules, triage pipelines,
and background workers. Provides real-time elapsed timers, status badges,
and task cancellation/inspection.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QDockWidget,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from kokertechdfs.theme.tokens import COLORS, FONT_FAMILY_MONO, FONT_SIZE_SM


@dataclass
class JobRecord:
    """Record of a scheduled or running engine action."""

    job_id: str
    action_id: str
    target: str
    status: str  # "running", "completed", "failed"
    start_time: datetime
    end_time: datetime | None = None
    result: dict[str, Any] | None = None


class JobMonitorWidget(QWidget):
    """Central table widget tracking background forensic jobs."""

    jobSelected = Signal(str)  # job_id

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._jobs: dict[str, JobRecord] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # Header toolbar
        header_row = QHBoxLayout()
        header_row.setSpacing(8)

        title = QLabel("TASK & JOB MONITOR")
        title.setStyleSheet(
            f"color: {COLORS['accent']}; font-weight: bold; font-size: {FONT_SIZE_SM}px;"
        )
        header_row.addWidget(title)

        self._active_count_label = QLabel("0 active jobs")
        self._active_count_label.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px;"
        )
        header_row.addWidget(self._active_count_label)

        header_row.addStretch()

        self._details_btn = QPushButton("View Details")
        self._details_btn.setEnabled(False)
        self._details_btn.clicked.connect(self._show_selected_details)
        header_row.addWidget(self._details_btn)

        self._clear_btn = QPushButton("Clear Completed")
        self._clear_btn.clicked.connect(self.clear_completed)
        header_row.addWidget(self._clear_btn)

        layout.addLayout(header_row)

        # Job table
        self._table = QTableWidget()
        self._table.setColumnCount(6)
        self._table.setHorizontalHeaderLabels(
            [
                "Job ID",
                "Action",
                "Target Device",
                "Status",
                "Started",
                "Duration",
            ]
        )
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.setAlternatingRowColors(True)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.itemSelectionChanged.connect(self._on_selection_changed)
        layout.addWidget(self._table, 1)

        # 1-second timer to update elapsed durations
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._refresh_durations)
        self._timer.start()

    def register_job(self, job_id: str, action_id: str, target: str = "") -> None:
        """Register a new running job."""
        record = JobRecord(
            job_id=job_id,
            action_id=action_id,
            target=target or "local",
            status="running",
            start_time=datetime.now(UTC),
        )
        self._jobs[job_id] = record
        self._insert_or_update_row(record)
        self._update_counts()

    def update_job(self, job_id: str, ok: bool, result: dict[str, Any] | None = None) -> None:
        """Mark a job as completed or failed."""
        record = self._jobs.get(job_id)
        if not record:
            return
        record.status = "completed" if ok else "failed"
        record.end_time = datetime.now(UTC)
        record.result = result or {}
        self._insert_or_update_row(record)
        self._update_counts()

    def _insert_or_update_row(self, record: JobRecord) -> None:
        row_idx = -1
        for row in range(self._table.rowCount()):
            item = self._table.item(row, 0)
            if item and item.text() == record.job_id:
                row_idx = row
                break

        if row_idx == -1:
            row_idx = self._table.rowCount()
            self._table.insertRow(row_idx)

        # Job ID
        id_item = QTableWidgetItem(record.job_id[:12])
        id_item.setData(Qt.ItemDataRole.UserRole, record.job_id)
        self._table.setItem(row_idx, 0, id_item)

        # Action ID
        self._table.setItem(row_idx, 1, QTableWidgetItem(record.action_id))

        # Target Device
        self._table.setItem(row_idx, 2, QTableWidgetItem(record.target))

        # Status Badge
        status_item = QTableWidgetItem(record.status.upper())
        if record.status == "completed":
            status_item.setForeground(Qt.GlobalColor.green)
        elif record.status == "failed":
            status_item.setForeground(Qt.GlobalColor.red)
        else:
            status_item.setForeground(Qt.GlobalColor.cyan)
        self._table.setItem(row_idx, 3, status_item)

        # Started
        start_str = record.start_time.strftime("%H:%M:%S")
        self._table.setItem(row_idx, 4, QTableWidgetItem(start_str))

        # Duration
        dur_str = self._format_duration(record)
        self._table.setItem(row_idx, 5, QTableWidgetItem(dur_str))

    def _format_duration(self, record: JobRecord) -> str:
        end = record.end_time or datetime.now(UTC)
        elapsed_sec = max(0, int((end - record.start_time).total_seconds()))
        mins, secs = divmod(elapsed_sec, 60)
        return f"{mins:02d}:{secs:02d}"

    def _refresh_durations(self) -> None:
        for row in range(self._table.rowCount()):
            item = self._table.item(row, 0)
            if not item:
                continue
            job_id = item.data(Qt.ItemDataRole.UserRole)
            record = self._jobs.get(job_id)
            if record and record.status == "running":
                self._table.setItem(row, 5, QTableWidgetItem(self._format_duration(record)))

    def clear_completed(self) -> None:
        """Clear finished jobs from table."""
        active_ids = {k: v for k, v in self._jobs.items() if v.status == "running"}
        self._jobs = active_ids
        self._table.setRowCount(0)
        for record in self._jobs.values():
            self._insert_or_update_row(record)
        self._update_counts()

    def _update_counts(self) -> None:
        active = sum(1 for j in self._jobs.values() if j.status == "running")
        self._active_count_label.setText(f"{active} active job{'s' if active != 1 else ''}")

    def _on_selection_changed(self) -> None:
        self._details_btn.setEnabled(len(self._table.selectedItems()) > 0)

    def _show_selected_details(self) -> None:
        selected_rows = self._table.selectionModel().selectedRows()
        if not selected_rows:
            return
        row = selected_rows[0].row()
        item = self._table.item(row, 0)
        if not item:
            return
        job_id = item.data(Qt.ItemDataRole.UserRole)
        record = self._jobs.get(job_id)
        if not record:
            return

        detail_text = (
            f"Job ID: {record.job_id}\n"
            f"Action: {record.action_id}\n"
            f"Target: {record.target}\n"
            f"Status: {record.status}\n"
            f"Started: {record.start_time.isoformat()}\n"
            f"Result: {record.result}\n"
        )
        QMessageBox.information(self, f"Job Details — {record.job_id}", detail_text)


class JobMonitorDock(QDockWidget):
    """Dockable container hosting the JobMonitorWidget."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Job Monitor", parent)
        self.setObjectName("jobMonitorDock")
        self.monitor = JobMonitorWidget(self)
        self.setWidget(self.monitor)
        self.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable
            | QDockWidget.DockWidgetFeature.DockWidgetFloatable
            | QDockWidget.DockWidgetFeature.DockWidgetClosable
        )
        self.setStyleSheet(f"""
            QDockWidget {{
                color: {COLORS["text_primary"]};
                font-family: {FONT_FAMILY_MONO};
            }}
            QDockWidget::title {{
                background: {COLORS["bg_elevated"]};
                padding: 6px;
                border-top: 1px solid {COLORS["border"]};
                color: {COLORS["accent"]};
            }}
        """)
