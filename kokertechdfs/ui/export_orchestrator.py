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

from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QWidget

from kokertechdfs.theme.tokens import COLORS

if TYPE_CHECKING:
    from kokertechdfs.ui.result_view import ResultView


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

            from kokertechdfs.exports import export_case_bundle

            outcome = export_case_bundle(
                self._case_dir,
                categories=filters.get("categories"),
                device_serials=filters.get("device_serials"),
                source_commands=filters.get("source_commands"),
                include_registered_artifacts=filters.get("include_registered_artifacts", False),
            )
            output = outcome.get("output", "")
            message = f"Bundle exported: {output}"
            self._banner(message, COLORS["success"])
            self._remember_export(output)
            self._open_exported_file(output)
        except Exception as exc:
            self._banner(f"Bundle export failed: {exc}", COLORS["error"])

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
