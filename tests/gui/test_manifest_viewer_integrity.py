"""The Integrity tab must not turn "could not compute" into "clean case".

``case_integrity_report`` used to be wrapped in ``except Exception: {}``, and the
tab then read every count with a ``0`` default: a failed check rendered as
Verified 0 / Modified 0 / Missing 0 in success colours, which is the strongest
positive statement the product can make — produced by the branch that knows
nothing. The tab now has five states: ``checking``, ``ok``, ``unavailable``,
``unreadable`` and ``not_loaded``.

The check itself now runs on a worker thread, because it hashes every artifact:
the dialog is built and shown first, and the tab fills in when the report
arrives. A test that reads the tab therefore waits for the state, it does not
assume the constructor finished the work.
"""

from __future__ import annotations

import json
import pathlib
import threading
import time

import pytest
from PySide6.QtWidgets import QLabel, QTableWidget, QTabWidget, QWidget

from kokertechdfs.ui.manifest_viewer import ARTIFACT_ROW_CAP, ManifestViewerDialog

pytestmark = pytest.mark.gui


def _case_dir(
    tmp_path: pathlib.Path,
    *,
    with_manifest: bool = True,
    artifacts: list[dict] | None = None,
    manifest_text: str | None = None,
) -> pathlib.Path:
    case_dir = tmp_path / "case"
    case_dir.mkdir()
    if with_manifest:
        payload = manifest_text or json.dumps(
            {
                "case_id": "CASE-INTEGRITY",
                "title": "Integrity case",
                "artifacts": artifacts or [],
            }
        )
        (case_dir / "case_manifest.json").write_text(payload, encoding="utf-8")
    return case_dir


def _integrity_page(dialog: ManifestViewerDialog) -> QWidget:
    tabs = dialog.findChildren(QTabWidget)[0]
    index = next(i for i in range(tabs.count()) if tabs.tabText(i) == "Integrity")
    page = tabs.widget(index)
    assert page is not None
    return page


def _label_text(page) -> str:
    return "\n".join(label.text() for label in page.findChildren(QLabel))


def _wait_for(qapp, predicate, timeout_s: float = 5.0) -> bool:
    """Process events until *predicate* holds, so the worker can deliver."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        qapp.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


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


def test_the_dialog_opens_before_the_integrity_report_finishes(
    qapp, tracked, monkeypatch, tmp_path
):
    """Hashing every artifact must not happen before the dialog exists."""
    started = threading.Event()
    release = threading.Event()

    def _slow(case_dir, cancel=None):
        started.set()
        # Blocks until the test has inspected the dialog it was constructed for.
        release.wait(5.0)
        return _report()

    monkeypatch.setattr("dfs.core.case.case_integrity_report", _slow)

    dialog = tracked(ManifestViewerDialog(case_dir=_case_dir(tmp_path)))

    assert started.wait(2.0), "the integrity check must run on a worker thread"
    assert dialog._integrity_state == "checking"
    page = _integrity_page(dialog)
    assert "Checking integrity" in _label_text(page)
    # No numeric table while the check runs: a zero table would read as a verdict.
    assert not page.findChildren(QTableWidget)

    release.set()
    assert _wait_for(qapp, lambda: dialog._integrity_state == "ok")


def test_a_computed_report_still_renders_the_numeric_table(qapp, tracked, monkeypatch, tmp_path):
    monkeypatch.setattr(
        "dfs.core.case.case_integrity_report", lambda case_dir, cancel=None: _report()
    )

    dialog = tracked(ManifestViewerDialog(case_dir=_case_dir(tmp_path)))
    assert _wait_for(qapp, lambda: dialog._integrity_state == "ok")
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


def test_a_report_that_raised_is_rendered_as_unavailable(qapp, tracked, monkeypatch, tmp_path):
    def _boom(case_dir, cancel=None):
        raise RuntimeError("manifest is locked by another process")

    monkeypatch.setattr("dfs.core.case.case_integrity_report", _boom)

    dialog = tracked(ManifestViewerDialog(case_dir=_case_dir(tmp_path)))
    assert _wait_for(qapp, lambda: dialog._integrity_state == "unavailable")
    page = _integrity_page(dialog)
    text = _label_text(page)

    assert "Integrity report unavailable" in text
    assert "could not be computed" in text
    assert "manifest is locked by another process" in text
    assert "not a clean result" in text
    # No numeric table at all: an absent table cannot be misread as zero findings.
    assert not page.findChildren(QTableWidget)


def test_no_manifest_is_reported_as_not_loaded_without_computing_a_report(
    qapp, tracked, monkeypatch, tmp_path
):
    def _must_not_run(case_dir, cancel=None):
        raise AssertionError("the integrity report must not be computed without a manifest")

    monkeypatch.setattr("dfs.core.case.case_integrity_report", _must_not_run)

    dialog = tracked(ManifestViewerDialog(case_dir=_case_dir(tmp_path, with_manifest=False)))
    page = _integrity_page(dialog)
    text = _label_text(page)

    assert dialog._integrity_state == "not_loaded"
    assert dialog._integrity_thread is None
    assert "Case not loaded" in text
    assert "case_manifest.json" in text
    assert not page.findChildren(QTableWidget)


def test_a_corrupt_manifest_is_unreadable_not_an_empty_case(qapp, tracked, monkeypatch, tmp_path):
    def _must_not_run(case_dir, cancel=None):
        raise AssertionError("an unreadable manifest has no report to compute")

    monkeypatch.setattr("dfs.core.case.case_integrity_report", _must_not_run)

    dialog = tracked(ManifestViewerDialog(case_dir=_case_dir(tmp_path, manifest_text="{not json")))
    page = _integrity_page(dialog)
    text = _label_text(page)

    assert dialog._integrity_state == "unreadable"
    assert "Manifest unreadable" in text
    assert "not an empty case" in text
    assert not page.findChildren(QTableWidget)
    # The artifacts tab must not say "no artifacts" either.
    assert "unreadable" in dialog._artifact_empty_label.text().lower()


def test_the_artifact_table_is_capped_with_a_visible_count(qapp, tracked, monkeypatch, tmp_path):
    artifacts = [{"artifact_id": f"a-{i:04d}", "category": "evidence"} for i in range(600)]
    monkeypatch.setattr(
        "dfs.core.case.case_integrity_report", lambda case_dir, cancel=None: _report()
    )

    dialog = tracked(ManifestViewerDialog(case_dir=_case_dir(tmp_path, artifacts=artifacts)))

    assert dialog._artifact_table.rowCount() == ARTIFACT_ROW_CAP
    label = dialog._artifact_count_label.text()
    assert f"{ARTIFACT_ROW_CAP} of 600" in label


def test_the_integrity_tab_names_the_case_record_verdict(qapp, tracked, monkeypatch, tmp_path):
    report = _report()
    report["summary"].update({"custody_chain_status": "verified", "case_record_status": "invalid"})
    monkeypatch.setattr("dfs.core.case.case_integrity_report", lambda case_dir, cancel=None: report)

    dialog = tracked(ManifestViewerDialog(case_dir=_case_dir(tmp_path)))
    assert _wait_for(qapp, lambda: dialog._integrity_state == "ok")

    text = _label_text(_integrity_page(dialog))
    assert "Chain of custody: verified" in text
    assert "Case record: invalid" in text


def test_closing_the_dialog_joins_the_integrity_worker(qapp, tracked, monkeypatch, tmp_path):
    release = threading.Event()
    started = threading.Event()

    def _slow(case_dir, cancel=None):
        started.set()
        release.wait(5.0)
        return _report()

    monkeypatch.setattr("dfs.core.case.case_integrity_report", _slow)

    dialog = tracked(ManifestViewerDialog(case_dir=_case_dir(tmp_path)))
    assert started.wait(2.0)
    dialog.stop(timeout_s=0.01)
    assert dialog._closed is True
    release.set()


def test_closing_the_dialog_cancels_the_integrity_worker(qapp, tracked, monkeypatch, tmp_path):
    """A closed dialog must not leave a daemon thread hashing the case."""
    started = threading.Event()
    cancelled = threading.Event()

    def _until_cancelled(case_dir, cancel=None):
        started.set()
        assert cancel is not None
        if cancel.wait(5.0):
            cancelled.set()
        raise RuntimeError("case integrity report cancelled")

    monkeypatch.setattr("dfs.core.case.case_integrity_report", _until_cancelled)

    dialog = tracked(ManifestViewerDialog(case_dir=_case_dir(tmp_path)))
    assert started.wait(2.0)
    dialog.stop(timeout_s=5.0)

    assert cancelled.is_set(), "closing the dialog must signal the worker to stop"
    assert dialog._integrity_thread is not None
    assert not dialog._integrity_thread.is_alive()
