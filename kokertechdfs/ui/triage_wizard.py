"""One-click rapid triage wizard for automated forensic acquisition.

Executes a pre-flight acquisition pipeline sequentially across:
1. Device Hardware & Build Properties (device.info)
2. Wi-Fi & Network Credentials (credentials.wifi)
3. Installed Applications & Attack Surface (security.app_sweep)
4. Geolocation & Spatial Tracking (extraction.location)

Every stage names an action the registry implements — a stage whose id no handler
knows fails on every run, which is how this wizard used to report two of its five
checks as broken. A wallet-secrets stage is not here because the action that does
that scan (`crypto.wallets`) reads a database path the wizard has no way to
supply from a serial; adding it back means registering a device-side action.

Runs in a responsive worker thread, updates live progress, and exports a
consolidated triage manifest directly to the active case.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QCloseEvent, QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from dfs.core.path_safety import safe_record_name
from kokertechdfs.theme.tokens import COLORS, FONT_FAMILY_MONO, FONT_SIZE_SM
from kokertechdfs.ui.fade_in_dialog import FadeInDialogMixin

#: How long the Close path waits for a stage to return before parking the
#: worker.  ``QThread.wait`` is the only way to know a stage has stopped
#: touching the device; a stage that outlives this is kept, not dropped.
_WORKER_WAIT_MS = 5000

#: Stages that outlived the wait.  The dialog is about to be destroyed, so the
#: worker cannot stay parented to it: a running ``QThread`` destroyed with its
#: parent aborts the interpreter, which is the failure ``workers.py`` was
#: written to prevent for module lanes.
_RETAINED_TRIAGE_WORKERS: list[_TriageWorker] = []
_RETAINED_LOCK = threading.Lock()


def retained_triage_workers() -> tuple[_TriageWorker, ...]:
    """Return the triage workers still finishing after their dialog closed."""
    with _RETAINED_LOCK:
        return tuple(_RETAINED_TRIAGE_WORKERS)


def _release_triage_worker(worker: _TriageWorker) -> None:
    """Drop a retained worker once its stage has returned.

    Nothing is scheduled for deletion here: ``finished`` is emitted from the
    worker's own thread, and freeing a Qt object there is the access violation
    ``tests/gui/conftest.py`` exists to avoid.  A stopped ``QThread`` can be
    collected from anywhere, so dropping the reference is enough.
    """
    with _RETAINED_LOCK:
        if worker in _RETAINED_TRIAGE_WORKERS:
            _RETAINED_TRIAGE_WORKERS.remove(worker)


@dataclass(frozen=True)
class TriageStage:
    """Definition of an automated triage acquisition step."""

    id: str
    label: str
    action_id: str
    description: str
    params_factory: Callable[[str, str | None, str | None], dict[str, Any]]


def _default_device_params(
    serial: str, case_id: str | None, case_dir: str | None
) -> dict[str, Any]:
    params: dict[str, Any] = {"serial": serial}
    if case_id:
        params["case_id"] = case_id
    if case_dir:
        params["case_dir"] = case_dir
    return params


TRIAGE_STAGES: tuple[TriageStage, ...] = (
    TriageStage(
        id="device_profile",
        label="1. Device & Build Profile",
        action_id="device.info",
        description="Query build release, SDK API, security patch, and hardware identifiers.",
        params_factory=_default_device_params,
    ),
    TriageStage(
        id="wifi_credentials",
        label="2. Wi-Fi & Network Credentials",
        action_id="credentials.wifi",
        description="Extract saved APEX and SoftAP network SSIDs, pre-shared keys, and configs.",
        params_factory=_default_device_params,
    ),
    TriageStage(
        id="app_sweep",
        label="3. App Sweep & Attack Surface",
        action_id="security.app_sweep",
        description="Audit installed 3rd-party applications, permissions, and debug flags.",
        params_factory=_default_device_params,
    ),
    TriageStage(
        id="location_history",
        label="4. Geolocation & Spatial Tracking",
        action_id="extraction.location",
        description="Extract GPS, cell tower, and Wi-Fi triangulated fixes and GeoJSON coordinates.",
        params_factory=_default_device_params,
    ),
)


class _TriageWorker(QThread):
    """Worker thread running selected triage stages sequentially."""

    stageStarted = Signal(str, str)  # stage_id, label
    stageCompleted = Signal(str, bool, dict)  # stage_id, ok, result_dict
    logEmitted = Signal(str, str)  # level, text
    progressChanged = Signal(int, int)  # current, total
    allCompleted = Signal(dict)  # consolidated_results

    def __init__(
        self,
        stages: list[TriageStage],
        callback: Callable[[str, dict[str, Any]], dict[str, Any]],
        serial: str,
        case_id: str | None = None,
        case_dir: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._stages = stages
        self._callback = callback
        self._serial = serial
        self._case_id = case_id
        self._case_dir = case_dir
        self._is_cancelled = False
        #: The stage whose action is running, so a dialog that gives up waiting
        #: can name the work it is leaving behind.
        self._current_stage_label: str | None = None

    @property
    def current_stage_label(self) -> str | None:
        """Label of the stage executing right now, or ``None`` between stages."""
        return self._current_stage_label

    def cancel(self) -> None:
        self._is_cancelled = True

    def run(self) -> None:
        consolidated: dict[str, Any] = {
            "device_serial": self._serial,
            "case_id": self._case_id,
            "timestamp": datetime.now(UTC).isoformat(),
            "stages": {},
            "cancelled": False,
        }

        total = len(self._stages)
        for idx, stage in enumerate(self._stages, start=1):
            if self._is_cancelled:
                self.logEmitted.emit("warning", "Triage pipeline cancelled by operator.")
                break

            self.progressChanged.emit(idx - 1, total)
            self._current_stage_label = stage.label
            self.stageStarted.emit(stage.id, stage.label)
            self.logEmitted.emit("info", f"Executing [{stage.action_id}] for {self._serial}...")

            params = stage.params_factory(self._serial, self._case_id, self._case_dir)
            # Checked again immediately before the engine call: a cancel that
            # arrives while the previous stage was finishing must not touch the
            # device one more time.
            if self._is_cancelled:
                self.logEmitted.emit("warning", "Triage pipeline cancelled by operator.")
                break
            try:
                result = self._callback(stage.action_id, params)
            except Exception as exc:
                result = {"ok": False, "error": str(exc)}

            ok = bool(result.get("ok", False))
            status_text = (
                "completed successfully"
                if ok
                else f"failed: {result.get('error', 'unknown error')}"
            )
            level = "info" if ok else "error"
            self.logEmitted.emit(level, f"[{stage.label}] {status_text}")

            consolidated["stages"][stage.id] = {
                "action_id": stage.action_id,
                "ok": ok,
                "result": result,
            }
            self.stageCompleted.emit(stage.id, ok, result)
            self._current_stage_label = None
            self.progressChanged.emit(idx, total)

        consolidated["cancelled"] = self._is_cancelled
        self.allCompleted.emit(consolidated)


class TriageWizardDialog(FadeInDialogMixin, QDialog):
    """Modal one-click rapid triage wizard for connected devices."""

    def __init__(
        self,
        callback: Callable[[str, dict[str, Any]], dict[str, Any]],
        device_serial: str,
        *,
        case_id: str | None = None,
        case_dir: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._callback = callback
        self._serial = device_serial
        self._case_id = case_id
        self._case_dir = case_dir
        self._worker: _TriageWorker | None = None
        self._consolidated_result: dict[str, Any] | None = None
        # The verdict has to come from the stages that actually ran, not from
        # the fact that the loop reached its end.
        self._selected_stage_ids: set[str] = set()
        self._stage_outcomes: dict[str, bool] = {}
        self._cancelled = False

        self.setWindowTitle(f"Rapid Forensic Triage — {device_serial}")
        self.setModal(True)
        self.setMinimumWidth(640)
        self.resize(720, 580)

        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # ── Header ────────────────────────────────────────────
        title = QLabel(f"Rapid Device Triage: {self._serial}")
        title.setStyleSheet(f"color: {COLORS['accent']}; font-size: 16px; font-weight: bold;")
        layout.addWidget(title)

        desc = QLabel(
            "Automate initial evidence acquisition. Selected modules will execute sequentially "
            "and attach verified forensic artifacts directly to the active case."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px;")
        layout.addWidget(desc)

        # ── Stage Selection ───────────────────────────────────
        group = QGroupBox("Triage Stages")
        group.setStyleSheet(f"color: {COLORS['text_primary']}; font-weight: bold;")
        group_layout = QVBoxLayout(group)
        group_layout.setSpacing(6)

        self._stage_checkboxes: dict[str, QCheckBox] = {}
        for stage in TRIAGE_STAGES:
            cb = QCheckBox(f"{stage.label} — {stage.description}")
            cb.setChecked(True)
            cb.setStyleSheet(f"color: {COLORS['text_primary']}; font-size: {FONT_SIZE_SM}px;")
            self._stage_checkboxes[stage.id] = cb
            group_layout.addWidget(cb)

        layout.addWidget(group)

        # ── Progress Bar & Status ─────────────────────────────
        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        self._progress_bar.setTextVisible(True)
        self._progress_bar.setStyleSheet(f"""
            QProgressBar {{
                border: 1px solid {COLORS["border"]};
                border-radius: 4px;
                text-align: center;
                color: {COLORS["text_primary"]};
                background: {COLORS["bg_input"]};
                height: 20px;
            }}
            QProgressBar::chunk {{
                background-color: {COLORS["accent"]};
            }}
        """)
        layout.addWidget(self._progress_bar)

        self._status_label = QLabel("Ready to start triage.")
        self._status_label.setStyleSheet(
            f"color: {COLORS['text_secondary']}; font-size: {FONT_SIZE_SM}px; font-style: italic;"
        )
        layout.addWidget(self._status_label)

        # ── Log Terminal ──────────────────────────────────────
        self._log_terminal = QPlainTextEdit()
        self._log_terminal.setReadOnly(True)
        self._log_terminal.setFont(QFont(FONT_FAMILY_MONO, FONT_SIZE_SM))
        self._log_terminal.setPlaceholderText("Triage acquisition logs will appear here...")
        self._log_terminal.setStyleSheet(f"""
            background: {COLORS["bg_input"]};
            color: {COLORS["text_primary"]};
            border: 1px solid {COLORS["border"]};
        """)
        layout.addWidget(self._log_terminal, 1)

        # ── Controls / Buttons ────────────────────────────────
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self._start_btn = QPushButton("🚀 Start Rapid Triage")
        self._start_btn.setDefault(True)
        self._start_btn.setStyleSheet(f"font-weight: bold; color: {COLORS['accent']};")
        self._start_btn.clicked.connect(self._start_triage)
        btn_row.addWidget(self._start_btn)

        self._export_btn = QPushButton("💾 Export Triage JSON")
        self._export_btn.setEnabled(False)
        self._export_btn.clicked.connect(self._export_triage_report)
        btn_row.addWidget(self._export_btn)

        btn_row.addStretch()

        self._close_btn = QPushButton("Close")
        self._close_btn.clicked.connect(self._on_close_clicked)
        btn_row.addWidget(self._close_btn)

        layout.addLayout(btn_row)

    def _start_triage(self) -> None:
        selected_stages = [
            stage
            for stage in TRIAGE_STAGES
            if self._stage_checkboxes.get(stage.id) and self._stage_checkboxes[stage.id].isChecked()
        ]
        if not selected_stages:
            self._status_label.setText("No triage stages selected.")
            return

        self._selected_stage_ids = {stage.id for stage in selected_stages}
        self._stage_outcomes = {}
        self._cancelled = False

        self._start_btn.setEnabled(False)
        for cb in self._stage_checkboxes.values():
            cb.setEnabled(False)

        self._log_terminal.clear()
        self._append_log(
            "INFO",
            f"Beginning triage sequence for {self._serial} ({len(selected_stages)} stages)...",
        )

        self._worker = _TriageWorker(
            selected_stages,
            self._callback,
            self._serial,
            self._case_id,
            self._case_dir,
            parent=self,
        )
        self._worker.progressChanged.connect(self._on_progress_changed)
        self._worker.stageStarted.connect(self._on_stage_started)
        self._worker.stageCompleted.connect(self._on_stage_completed)
        self._worker.logEmitted.connect(self._append_log)
        self._worker.allCompleted.connect(self._on_all_completed)
        self._worker.start()

    def _on_progress_changed(self, current: int, total: int) -> None:
        pct = int((current / total) * 100) if total > 0 else 0
        self._progress_bar.setValue(pct)

    def _on_stage_started(self, stage_id: str, label: str) -> None:
        self._status_label.setText(f"Running: {label}...")

    def _on_stage_completed(self, stage_id: str, ok: bool, result: dict[str, Any]) -> None:
        self._stage_outcomes[stage_id] = ok

    def _append_log(self, level: str, text: str) -> None:
        timestamp = datetime.now(UTC).strftime("%H:%M:%S")
        self._log_terminal.appendPlainText(f"[{timestamp}] [{level.upper()}] {text}")

    def _set_status(self, text: str, colour: str) -> None:
        self._status_label.setText(text)
        self._status_label.setStyleSheet(f"color: {colour}; font-weight: bold;")

    def _outcome(self, results: dict[str, Any]) -> tuple[str, str]:
        """Return (status text, colour) from the stages that actually ran."""
        stages = results.get("stages") or {
            stage_id: {"ok": ok} for stage_id, ok in self._stage_outcomes.items()
        }
        selected = [stage for stage in TRIAGE_STAGES if stage.id in self._selected_stage_ids] or [
            stage for stage in TRIAGE_STAGES if stage.id in stages
        ]
        total = len(selected)
        failed = [
            stage.label
            for stage in selected
            if stage.id in stages and not stages[stage.id].get("ok")
        ]
        unreached = [stage.label for stage in selected if stage.id not in stages]
        succeeded = sum(1 for stage in selected if stages.get(stage.id, {}).get("ok"))

        if results.get("cancelled") or self._cancelled:
            return (
                f"⚠️ Triage cancelled — {succeeded} of {total} stage(s) completed before it stopped.",
                COLORS["warning"],
            )
        if not failed and not unreached:
            return ("✅ Rapid triage completed.", COLORS["success"])
        if succeeded == 0:
            return (
                "❌ Rapid triage failed — none of the selected stages completed: "
                + ", ".join(failed + unreached),
                COLORS["error"],
            )
        parts = failed + ([f"did not run: {', '.join(unreached)}"] if unreached else [])
        return (
            f"⚠️ Triage completed with issues — {len(failed)} of {total} stage(s) failed: "
            + ", ".join(parts),
            COLORS["warning"],
        )

    def _on_all_completed(self, results: dict[str, Any]) -> None:
        self._consolidated_result = results
        self._progress_bar.setValue(100)
        text, colour = self._outcome(results)
        self._set_status(text, colour)
        self._start_btn.setText("Restart Triage")
        self._start_btn.setEnabled(True)
        self._export_btn.setEnabled(True)
        for cb in self._stage_checkboxes.values():
            cb.setEnabled(True)

        if results.get("cancelled") or self._cancelled:
            self._append_log("WARNING", "Triage was cancelled; no summary was written.")
            return
        if self._case_dir:
            self._write_summary(results, Path(self._case_dir))

    def _write_summary(self, results: dict[str, Any], case_dir: Path) -> None:
        """Write the triage summary into the case and register it as an artifact."""
        # An ADB-over-TCP serial is ``host:port``, and ':' is illegal in a Windows
        # filename: the write raised and a whole triage run produced no evidence.
        out_file = case_dir / f"triage_summary_{safe_record_name(self._serial)}.json"
        try:
            out_file.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
        except OSError as exc:
            # The run did happen; its summary did not reach the case. That is an
            # error state, not a warning the operator has to find in the log.
            self._append_log("WARNING", f"Failed to auto-save to case directory: {exc}")
            self._set_status(f"⚠️ Triage summary was not saved: {exc}", COLORS["error"])
            return

        try:
            from dfs.core._case_artifacts import register_case_artifact

            artifact = register_case_artifact(
                case_dir=case_dir,
                path=out_file,
                category="triage-summary",
                source_command="gui.triage",
                device_serial=self._serial,
                metadata={
                    "case_id": self._case_id,
                    "stage_count": len(results.get("stages") or {}),
                    "outcome": self._status_label.text(),
                },
                description=f"Rapid triage summary for {self._serial}",
            )
        except Exception as exc:  # noqa: BLE001 — a registration failure is reported, not raised
            self._append_log(
                "WARNING",
                f"Saved {out_file.name} but could not register it in the case: {exc}",
            )
            return
        self._append_log(
            "INFO",
            f"Auto-saved and registered triage report in the case: {out_file.name} ({artifact.path})",
        )

    def _export_triage_report(self) -> None:
        if not self._consolidated_result:
            return
        default_name = (
            f"triage_report_{self._serial}_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}.json"
        )
        save_path, _ = QFileDialog.getSaveFileName(
            self, "Export Triage JSON", default_name, "JSON Files (*.json)"
        )
        if save_path:
            Path(save_path).write_text(
                json.dumps(self._consolidated_result, indent=2), encoding="utf-8"
            )
            self._append_log("INFO", f"Exported triage report to {save_path}")

    def _stop_worker(self) -> None:
        """Cancel a running pipeline and wait for it to stop touching the device.

        ``worker.wait()`` returning ``False`` used to be discarded: the dialog was
        then destroyed with the worker parented to it, and Qt aborted the whole
        interpreter ("QThread: Destroyed while thread is still running").  A stage
        that outlives the wait is detached from the dying dialog, retained at
        module scope, and reported — the run is still live, and saying so is the
        difference between a cancelled triage and a silently abandoned one.
        """
        self._cancelled = True
        worker = self._worker
        if worker is None or not worker.isRunning():
            return
        worker.cancel()
        if worker.wait(_WORKER_WAIT_MS):
            return
        worker.setParent(None)
        with _RETAINED_LOCK:
            _RETAINED_TRIAGE_WORKERS.append(worker)
        worker.finished.connect(lambda w=worker: _release_triage_worker(w))
        stage = worker.current_stage_label or "A triage stage"
        self._append_log(
            "WARNING",
            f"{stage} was still running after {_WORKER_WAIT_MS / 1000:g}s; it is finishing "
            "in the background and the wizard will not wait for it. "
            "No summary is written for a cancelled run.",
        )

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 — Qt naming
        # The title-bar X used to bypass the Close button entirely, leaving the
        # acquisition running against the device after the examiner left.
        self._stop_worker()
        super().closeEvent(event)

    def reject(self) -> None:
        # Escape and programmatic rejects follow the same path as Close.
        self._stop_worker()
        super().reject()

    def _on_close_clicked(self) -> None:
        self._stop_worker()
        self.accept()
