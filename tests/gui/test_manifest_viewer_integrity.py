"""The Integrity tab must not turn "could not compute" into "clean case".

``case_integrity_report`` used to be wrapped in ``except Exception: {}``, and the
tab then read every count with a ``0`` default: a failed check rendered as
Verified 0 / Modified 0 / Missing 0 in success colours, which is the strongest
positive statement the product can make — produced by the branch that knows
nothing. The tab now has three states: ``ok``, ``unavailable`` and ``not_loaded``.
"""

from __future__ import annotations

import json
import pathlib

import pytest
from PySide6.QtWidgets import QLabel, QTableWidget, QTabWidget, QWidget

from kokertechdfs.ui.manifest_viewer import ManifestViewerDialog

pytestmark = pytest.mark.gui


def _case_dir(tmp_path: pathlib.Path, *, with_manifest: bool = True) -> pathlib.Path:
    case_dir = tmp_path / "case"
    case_dir.mkdir()
    if with_manifest:
        (case_dir / "case_manifest.json").write_text(
            json.dumps({"case_id": "CASE-INTEGRITY", "title": "Integrity case"}),
            encoding="utf-8",
        )
    return case_dir


def _integrity_page(dialog: ManifestViewerDialog) -> QWidget:
    tabs = dialog.findChildren(QTabWidget)[0]
    index = next(i for i in range(tabs.count()) if tabs.tabText(i) == "Integrity")
    page = tabs.widget(index)
    assert page is not None
    return page


def _label_text(page) -> str:
    return "\n".join(label.text() for label in page.findChildren(QLabel))


def _report() -> dict:
    return {
        "summary": {
            "verified_count": 3,
            "modified_count": 0,
            "missing_count": 0,
            "unreadable_count": 0,
            "unsupported_count": 0,
            "artifact_count": 3,
        },
        "custody_chain": {"verification": {"status": "ok"}},
        "artifacts": [],
        "advisory": "",
    }


def test_a_computed_report_still_renders_the_numeric_table(qapp, tracked, monkeypatch, tmp_path):
    monkeypatch.setattr("dfs.core.case.case_integrity_report", lambda case_dir: _report())

    dialog = tracked(ManifestViewerDialog(case_dir=_case_dir(tmp_path)))
    page = _integrity_page(dialog)
    tables = page.findChildren(QTableWidget)

    assert tables, "the ok state must still show the summary table"
    summary = tables[0]
    metrics = {
        summary.item(row, 0).text(): summary.item(row, 1).text()
        for row in range(summary.rowCount())
    }
    assert metrics["Verified"] == "3"
    assert metrics["Total"] == "3"
    qapp.processEvents()


def test_a_report_that_raised_is_rendered_as_unavailable(qapp, tracked, monkeypatch, tmp_path):
    def _boom(case_dir):
        raise RuntimeError("manifest is locked by another process")

    monkeypatch.setattr("dfs.core.case.case_integrity_report", _boom)

    dialog = tracked(ManifestViewerDialog(case_dir=_case_dir(tmp_path)))
    page = _integrity_page(dialog)
    text = _label_text(page)

    assert "Integrity report unavailable" in text
    assert "could not be computed" in text
    assert "manifest is locked by another process" in text
    assert "not a clean result" in text
    # No numeric table at all: an absent table cannot be misread as zero findings.
    assert not page.findChildren(QTableWidget)
    qapp.processEvents()


def test_no_manifest_is_reported_as_not_loaded_without_computing_a_report(
    qapp, tracked, monkeypatch, tmp_path
):
    def _must_not_run(case_dir):
        raise AssertionError("the integrity report must not be computed without a manifest")

    monkeypatch.setattr("dfs.core.case.case_integrity_report", _must_not_run)

    dialog = tracked(ManifestViewerDialog(case_dir=_case_dir(tmp_path, with_manifest=False)))
    page = _integrity_page(dialog)
    text = _label_text(page)

    assert "Case not loaded" in text
    assert "case_manifest.json" in text
    assert not page.findChildren(QTableWidget)
    qapp.processEvents()
