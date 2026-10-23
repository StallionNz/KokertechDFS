"""A bundle export must not lose its filters silently.

``_discover_bundle_filters`` returned three empty lists on any exception, and
both the dialog and ``export_case_bundle`` read an empty list as "all". A case
whose manifest could not be read therefore exported everything, with no filter
controls and no warning — the failure widened the export instead of blocking it.
"""

from __future__ import annotations

import pathlib

import pytest
from PySide6.QtWidgets import QLabel, QPushButton

from kokertechdfs.ui.export_dialog import BundleExportDialog
from kokertechdfs.ui.export_orchestrator import ExportOrchestrator

pytestmark = pytest.mark.gui


def _labels(dialog: BundleExportDialog) -> str:
    """Return every label's text in the dialog, joined."""
    return "\n".join(label.text() for label in dialog.findChildren(QLabel))


def _button(dialog: BundleExportDialog, accessible_name: str) -> QPushButton:
    """Return the button with *accessible_name*, or fail naming what is there."""
    for button in dialog.findChildren(QPushButton):
        if button.accessibleName() == accessible_name:
            return button
    names = [button.accessibleName() for button in dialog.findChildren(QPushButton)]
    raise AssertionError(f"no button named {accessible_name!r}; found {names}")


def _dialog(tmp_path: pathlib.Path, **kwargs) -> BundleExportDialog:
    return BundleExportDialog(case_dir=tmp_path, **kwargs)


def test_an_unreadable_manifest_warns_and_gates_the_export(qapp, tmp_path: pathlib.Path) -> None:
    dialog = _dialog(
        tmp_path,
        available_categories=[],
        filters_error="OSError: case_manifest.json is truncated",
    )
    qapp.processEvents()

    text = _labels(dialog)
    assert "could not be read" in text
    assert "EVERY artifact" in text
    assert "OSError: case_manifest.json is truncated" in text

    export_button = _button(dialog, "Export bundle")
    assert not export_button.isEnabled(), "an unscoped export must not be one click away"

    acknowledgement = _button(dialog, "Export everything acknowledgement")
    acknowledgement.setChecked(True)
    qapp.processEvents()

    assert export_button.isEnabled()
    assert dialog.selection()["filters_unavailable"] is True

    acknowledgement.setChecked(False)
    qapp.processEvents()
    assert not export_button.isEnabled(), "unchecking the acknowledgement must re-block"


def test_a_readable_manifest_keeps_the_existing_dialog(qapp, tmp_path: pathlib.Path) -> None:
    dialog = _dialog(tmp_path, available_categories=["credentials", "network"])
    qapp.processEvents()

    assert _button(dialog, "Export bundle").isEnabled()
    assert "could not be read" not in _labels(dialog)
    assert "filters_unavailable" not in dialog.selection()


def test_a_manifest_load_failure_is_reported_not_swallowed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    import dfs.core.case

    def _raise(_path):
        raise OSError("case_manifest.json is truncated")

    monkeypatch.setattr(dfs.core.case, "load_case_manifest", _raise)
    orchestrator = ExportOrchestrator({"id": "test.module"}, None)
    orchestrator.set_case_context("CASE-1", str(tmp_path))

    categories, devices, commands, error = orchestrator._discover_bundle_filters()

    assert (categories, devices, commands) == ([], [], [])
    assert error is not None
    assert "OSError" in error
    assert "truncated" in error


def test_no_active_case_is_not_a_manifest_failure(tmp_path: pathlib.Path) -> None:
    orchestrator = ExportOrchestrator({"id": "test.module"}, None)

    assert orchestrator._discover_bundle_filters() == ([], [], [], None)
