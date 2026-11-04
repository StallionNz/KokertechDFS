"""The bundle-export banner must name the zip, not an empty path.

``ExportOrchestrator.bundle_export`` reads ``outcome["output"]`` and the wrapper
never set it, so the operator saw ``Bundle exported: `` with no file, and
``set_last_export("")`` left the Open Report button disabled. The zip itself was
written; only the surface that points at it was blank.
"""

from __future__ import annotations

import pathlib
import time

import pytest

from dfs.core.case import create_case_workspace, register_case_artifact
from kokertechdfs.ui.export_orchestrator import ExportOrchestrator
from kokertechdfs.ui.result_view import ResultView

pytestmark = pytest.mark.gui

BANNER_PREFIX = "Bundle exported: "


def _pump_until(qapp, condition, timeout: float = 20.0) -> bool:
    """Run the loop until *condition* holds: the export now runs off the GUI thread."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        qapp.processEvents()
        if condition():
            return True
        time.sleep(0.005)
    qapp.processEvents()
    return condition()


def _case(tmp_path: pathlib.Path) -> pathlib.Path:
    case_dir = create_case_workspace(
        case_dir=tmp_path / "case",
        case_id="CASE-BUNDLE",
        examiner="examiner@example.com",
        title="Bundle",
    )
    artifact = case_dir / "evidence" / "capture.bin"
    artifact.write_bytes(b"evidence")
    register_case_artifact(
        case_dir=case_dir, path=artifact, category="forensics-dump", source_command="gui"
    )
    return case_dir


class _AcceptedBundleDialog:
    """Stand-in for the modal dialog: no one is here to click Export."""

    class DialogCode:
        Accepted = 1

    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs

    def exec(self) -> int:
        return self.DialogCode.Accepted

    def selection(self) -> dict:
        return {}


def test_the_banner_names_the_written_bundle_and_arms_open_report(
    qapp, tracked, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    case_dir = _case(tmp_path)
    monkeypatch.setattr("kokertechdfs.ui.export_dialog.BundleExportDialog", _AcceptedBundleDialog)
    # No browser in a test: report success so the banner is not replaced by
    # "Could not open …" before it can be read.
    monkeypatch.setattr("kokertechdfs.exports.open_exported_file", lambda path: True)

    view = tracked(ResultView())
    orchestrator = ExportOrchestrator({"id": "bundle"}, view)
    orchestrator.set_case_context("CASE-BUNDLE", str(case_dir))

    orchestrator.bundle_export()
    assert _pump_until(qapp, lambda: view.banner.text().startswith(BANNER_PREFIX)), (
        view.banner.text()
    )

    banner = view.banner.text()
    assert banner.startswith(BANNER_PREFIX), banner
    output = pathlib.Path(banner[len(BANNER_PREFIX) :].strip())
    assert output.is_file(), f"the banner names no bundle: {banner!r}"
    assert output.parent == case_dir / "exports", output
    assert view.open_button.isEnabled(), "Open Report must point at the bundle just written"
