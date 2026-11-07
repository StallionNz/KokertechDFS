"""Export orchestration extracted from ModuleWindow.

:class:`ExportOrchestrator` handles single-file export (JSON/HTML/PDF)
with a format dialog, filtered bundle export, and opening the exported
file in a desktop browser.

Usage::

    orchestrator = ExportOrchestrator(
        module=module_dict,
        result_view=self._result_view,
    )
    orchestrator.set_case_context(case_id, case_dir)
    orchestrator.set_demo_mode(True)
    orchestrator.export_result("json")
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtWidgets import QWidget

from kokertechdfs.theme.tokens import COLORS

_log = logging.getLogger(__name__)

# The export join polls at the cadence the lane waits use, so a close path has
# one rhythm rather than two.
_EXPORT_JOIN_POLL_MS = 25

if TYPE_CHECKING:
    from kokertechdfs.ui.result_view import ResultView


class _BundleExportWorker(QThread):
    """One bundle export, off the GUI thread.

    ``export_case_bundle`` hashes every registered artifact and deflates the
    archive; run in the button's slot it stopped the event loop for as long as
    the case is large.  The worker reports the engine's own ``(written, total)``
    counts and can be cancelled between artifacts.
    """

    progress = Signal(int, int)
    succeeded = Signal(dict)
    cancelled = Signal()
    failed = Signal(str)

    def __init__(
        self,
        case_dir: str,
        filters: dict[str, Any],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._case_dir = case_dir
        self._filters = filters
        self._cancel = threading.Event()

    def cancel(self) -> None:
        """Ask the engine to stop at the next artifact boundary."""
        self._cancel.set()

    def run(self) -> None:
        from dfs.core.exceptions import ExportCancelled
        from kokertechdfs.exports import export_case_bundle

        try:
            outcome = export_case_bundle(
                self._case_dir,
                categories=self._filters.get("categories"),
                device_serials=self._filters.get("device_serials"),
                source_commands=self._filters.get("source_commands"),
                include_registered_artifacts=self._filters.get(
                    "include_registered_artifacts", False
                ),
                progress=self.progress.emit,
                cancelled=self._cancel.is_set,
            )
        except ExportCancelled:
            self.cancelled.emit()
        except Exception as exc:  # noqa: BLE001 — reported to the operator, not raised
            self.failed.emit(f"{type(exc).__name__}: {exc}")
        else:
            self.succeeded.emit(outcome)


#: Workers are referenced here (not only by the orchestrator) so destroying an
#: orchestrator cannot destroy a ``QThread`` that is still running.  A window
#: closed mid-export joins the worker with ``wait_for_export``, but that join is
#: bounded: when the export outlives it the worker used to go down with its
#: parent, which Qt answers with a native abort — the GUI suite saw it as an
#: access violation in an unrelated test's teardown, because the freed C++ object
#: was walked later.  Each worker removes itself on ``finished``.
_RUNNING_EXPORT_WORKERS: set[_BundleExportWorker] = set()


def _release_export_worker(worker: _BundleExportWorker) -> None:
    """Drop the retention taken by ``_start_bundle_export``."""
    _RUNNING_EXPORT_WORKERS.discard(worker)
    worker.deleteLater()


class ExportOrchestrator(QObject):
    """Handles export flows for a single module window.

    Args:
        module: The catalog module dict (for the stem/id).
        result_view: The :class:`ResultView` to show banners and logs on.
        parent: Parent widget for dialogs.
    """

    def __init__(
        self,
        module: dict[str, Any],
        result_view: ResultView | None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._module = module
        self._result_view = result_view
        self._case_id: str | None = None
        self._case_dir: str | None = None
        self._demo_mode: bool = False
        #: The running bundle export, if any.  Held so the thread cannot be
        #: collected while it runs and so a second click cancels it.
        self._export_worker: _BundleExportWorker | None = None

    def set_case_context(self, case_id: str | None, case_dir: str | None) -> None:
        """Set the active case context for exports."""
        self._case_id = case_id
        self._case_dir = case_dir

    def set_demo_mode(self, enabled: bool) -> None:
        """Toggle demo mode — affects export parameters."""
        self._demo_mode = enabled

    # -- Result-view notifications -------------------------------------------
    # A module window constructs the orchestrator without a result view, so
    # every notification is optional: calling one must never be the difference
    # between an export and a crash.

    def _banner(self, message: str, color: str) -> None:
        if self._result_view is not None:
            self._result_view.show_banner(message, color)

    def _remember_export(self, path: str) -> None:
        if self._result_view is not None:
            self._result_view.set_last_export(path)

    def _log(self, level: str, message: str) -> None:
        if self._result_view is not None:
            self._result_view.append_log(level, message)

    def _dialog_parent(self) -> QWidget | None:
        parent = self.parent()
        return parent if isinstance(parent, QWidget) else None

    # -- Single-file export --------------------------------------------------

    def export_result(self, format_name: str, result: dict) -> None:
        """Export the last action result in the given format.

        Opens a format dialog, exports the result, shows a banner, and
        opens the file in a browser.
        """
        if not isinstance(result, dict):
            self._banner("Export failed: action result is invalid.", COLORS["error"])
            return
        try:
            from kokertechdfs.ui.export_dialog import ExportFormatDialog

            stem = str(self._module.get("id", "result"))
            dlg = ExportFormatDialog(
                filename_stem=stem,
                case_dir=self._case_dir,
                default_format=format_name,
                parent=self._dialog_parent(),
            )
            if dlg.exec() != dlg.DialogCode.Accepted:
                return
            chosen_format, output_path = dlg.selection()

            from kokertechdfs.exports import export_result

            if self._demo_mode:
                outcome = export_result(
                    result,
                    chosen_format,
                    case_id=None,
                    case_dir=None,
                    output_dir=None,
                    filename_stem=stem,
                    demo=True,
                )
            else:
                outcome = export_result(
                    result,
                    chosen_format,
                    case_id=self._case_id,
                    case_dir=self._case_dir,
                    filename_stem=stem,
                    demo=False,
                )
            message = f"Exported {outcome['format'].upper()}: {outcome['output']}"
            if outcome.get("degraded"):
                message += " (PDF backend unavailable; saved HTML)"
            self._banner(message, COLORS["success"])
            self._remember_export(outcome["output"])
            self._open_exported_file(outcome["output"])
        except Exception as exc:
            self._banner(f"Export failed: {exc}", COLORS["error"])

    # -- Bundle export -------------------------------------------------------

    def bundle_export(self) -> None:
        """Open the bundle export dialog and create a filtered ZIP."""
        if not self._case_dir:
            self._banner("Bundle export requires an active case.", COLORS["warning"])
            return
        if self.export_in_progress():
            # The same button is the cancel while an export runs: a second
            # dialog would race two writers on one output path.
            self.cancel_export()
            return
        try:
            from kokertechdfs.ui.export_dialog import BundleExportDialog

            categories, devices, commands, filters_error = self._discover_bundle_filters()
            dlg = BundleExportDialog(
                case_dir=self._case_dir,
                available_categories=categories,
                available_devices=devices,
                available_commands=commands,
                filters_error=filters_error,
                parent=self._dialog_parent(),
            )
            if dlg.exec() != dlg.DialogCode.Accepted:
                return
            filters = dlg.selection()
            if filters_error:
                # The dialog made the operator acknowledge it; the export still
                # deserves a line saying the bundle is unfiltered and why.
                self._log(
                    "warning",
                    "Bundle exported without filters: the case manifest could not be read "
                    f"({filters_error})",
                )

            self._start_bundle_export(filters)
        except Exception as exc:
            self._banner(f"Bundle export failed: {exc}", COLORS["error"])

    def _start_bundle_export(self, filters: dict[str, Any]) -> None:
        """Run the export on a worker lane, with progress and a cancel."""
        assert self._case_dir is not None
        # No parent: a child QThread would be destroyed with this orchestrator,
        # and a running thread cannot be destroyed.  `_RUNNING_EXPORT_WORKERS`
        # keeps it alive until it finishes on its own.
        worker = _BundleExportWorker(self._case_dir, filters)
        worker.progress.connect(self._on_export_progress)
        worker.succeeded.connect(self._on_export_succeeded)
        worker.cancelled.connect(self._on_export_cancelled)
        worker.failed.connect(self._on_export_failed)
        worker.finished.connect(self._on_export_worker_finished)
        worker.finished.connect(lambda w=worker: _release_export_worker(w))
        _RUNNING_EXPORT_WORKERS.add(worker)
        self._export_worker = worker
        self._set_cancel_mode(True)
        self._banner("Exporting…", COLORS["warning"])
        self._log("info", f"Exporting case bundle from {self._case_dir}")
        worker.start()

    # -- Worker callbacks ----------------------------------------------------

    def export_in_progress(self) -> bool:
        """True while a bundle export is running."""
        worker = self._export_worker
        return worker is not None and worker.isRunning()

    def cancel_export(self) -> bool:
        """Cancel the running export; returns False when there is none."""
        worker = self._export_worker
        if worker is None or not worker.isRunning():
            return False
        worker.cancel()
        self._banner("Cancelling the bundle export…", COLORS["warning"])
        self._log("warning", "Bundle export cancelled by the operator; no bundle is published.")
        return True

    def wait_for_export(
        self, timeout_ms: int = 5000, *, pump: Callable[[], None] | None = None
    ) -> bool:
        """Join the export thread before the owning window is destroyed.

        The join is the last thing ``closeEvent`` does after asking the export
        to cancel, and a cancel only lands between artifacts, so one large
        artifact can hold it for the whole timeout.  ``worker.wait(timeout_ms)``
        spent that time with the event loop stopped; the join now proceeds in
        ``_EXPORT_JOIN_POLL_MS`` slices and *pump* runs between them — the same
        shape ``WorkerScheduler.finish_lanes`` uses for the lanes.  Without a
        pump this is the blocking join it always was.

        Returns False when the worker outlived *timeout_ms*; the caller keeps
        the window open rather than destroying a live thread.
        """
        worker = self._export_worker
        if worker is None:
            return True
        deadline = time.monotonic() + (timeout_ms / 1000)
        while worker.isRunning():
            if pump is not None:
                try:
                    pump()
                except Exception:  # noqa: BLE001 — a broken pump must not hang the close
                    _log.exception("export-join pump raised; continuing the wait")
            if worker.wait(_EXPORT_JOIN_POLL_MS):
                return True
            if time.monotonic() >= deadline:
                return False
        return True

    def _set_cancel_mode(self, active: bool) -> None:
        if self._result_view is not None:
            self._result_view.set_bundle_cancel_mode(active)

    def _on_export_progress(self, written: int, total: int) -> None:
        self._banner(f"Exporting… ({written} of {total} artifacts)", COLORS["warning"])

    def _on_export_succeeded(self, outcome: dict[str, Any]) -> None:
        output = outcome.get("output", "")
        self._banner(f"Bundle exported: {output}", COLORS["success"])
        self._remember_export(output)
        self._open_exported_file(output)

    def _on_export_cancelled(self) -> None:
        self._banner("Bundle export cancelled — no bundle was published.", COLORS["warning"])
        self._log("warning", "Bundle export cancelled; the partial archive was discarded.")

    def _on_export_failed(self, message: str) -> None:
        self._banner(f"Bundle export failed: {message}", COLORS["error"])

    def _on_export_worker_finished(self) -> None:
        # The retention set owns the deletion: this slot stops firing as soon as
        # the orchestrator is destroyed, and the export may finish after that.
        self._set_cancel_mode(False)
        self._export_worker = None

    # -- Helpers -------------------------------------------------------------

    def _discover_bundle_filters(
        self,
    ) -> tuple[list[str], list[str], list[str], str | None]:
        """Return (categories, devices, source_commands, error) from the manifest.

        An unreadable manifest used to yield three empty lists, which every
        consumer reads as "all" — the failure widened the export instead of
        blocking it. The fourth element carries the reason so the dialog can
        warn and make the operator acknowledge an unfiltered bundle.
        """
        case_dir = self._case_dir
        if not case_dir:
            return [], [], [], None
        try:
            from pathlib import Path

            from dfs.core.case import load_case_manifest

            manifest = load_case_manifest(Path(case_dir))
            categories = sorted({a.category for a in manifest.artifacts})
            devices = sorted({a.device_serial for a in manifest.artifacts if a.device_serial})
            commands = sorted({a.source_command for a in manifest.artifacts if a.source_command})
            return categories, devices, commands, None
        except Exception as exc:
            return [], [], [], f"{type(exc).__name__}: {exc}"

    def _open_exported_file(self, path: str) -> None:
        """Open an export in a desktop browser."""
        from kokertechdfs.exports import open_exported_file

        if open_exported_file(path):
            self._log("info", f"Opened {path}")
        else:
            self._banner(f"Could not open {path}", COLORS["error"])
