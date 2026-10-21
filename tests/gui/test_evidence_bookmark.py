"""Flagging evidence must write a case record, not just a status message.

The result view used to paint "Evidence Bookmarked to Case" while the only
handler discarded the payload, so the operator was told twice that a finding
was filed and the case contained nothing.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from dfs.core.case import create_case_workspace, load_case_manifest
from kokertechdfs.ui.case_context_dialog import ActiveCase
from kokertechdfs.ui.main_window import MainWindow
from kokertechdfs.ui.result_view import ResultView

pytestmark = pytest.mark.gui


def _active_case(tmp_path: Path) -> ActiveCase:
    case_dir = create_case_workspace(
        case_dir=tmp_path / "case",
        case_id="CASE-BOOKMARK",
        examiner="examiner@example.com",
        title="Bookmark case",
    )
    return ActiveCase("CASE-BOOKMARK", "Bookmark case", case_dir)


def _window(active_case: ActiveCase | None = None) -> MainWindow:
    return MainWindow(
        catalog={"modules": []},
        active_case=active_case,
        case_persistor=lambda _value: None,
    )


def _flag(window: MainWindow, payload: dict[str, Any]) -> ResultView:
    view = ResultView()
    view.evidenceFlagged.connect(window._on_evidence_flagged)
    view.show_result(payload)
    view._flag_current_evidence()
    return view


def test_flagging_evidence_files_a_case_artifact(tmp_path: Path, qapp) -> None:
    active = _active_case(tmp_path)
    window = _window(active)
    view = _flag(window, {"ok": True, "message": "scan complete", "data": {"secret": "value"}})
    try:
        artifacts = load_case_manifest(active.case_dir).artifacts
        assert len(artifacts) == 1
        artifact = artifacts[0]
        assert artifact.category == "evidence-bookmark"
        assert artifact.source_command == "gui.evidence.flag"

        stored = Path(artifact.path)
        bookmark_path = stored if stored.is_absolute() else Path(active.case_dir) / stored
        record = json.loads(bookmark_path.read_text(encoding="utf-8"))
        assert record["evidence"] == {"secret": "value"}
        assert record["case_id"] == "CASE-BOOKMARK"

        message = window.get_status_bar()._msg_label.text()
        assert artifact.path in message
        assert "CASE-BOOKMARK" in message
    finally:
        view.deleteLater()
        window.close()


def test_flagging_without_a_case_does_not_claim_a_case_write(qapp) -> None:
    window = _window()
    view = _flag(window, {"ok": True, "data": {"secret": "value"}})
    try:
        message = window.get_status_bar()._msg_label.text()
        assert "not filed" in message.lower()
        assert "bookmarked to" not in message.lower()
    finally:
        view.deleteLater()
        window.close()


def test_a_failed_bookmark_is_reported_as_a_failure(tmp_path: Path, qapp, monkeypatch) -> None:
    active = _active_case(tmp_path)
    window = _window(active)

    def _boom(*_args: Any, **_kwargs: Any) -> str:
        raise OSError("case store is read-only")

    monkeypatch.setattr("kokertechdfs.ui.main_window.write_evidence_bookmark", _boom)
    view = _flag(window, {"ok": True, "data": {"secret": "value"}})
    try:
        message = window.get_status_bar()._msg_label.text()
        assert "failed" in message.lower()
        assert "read-only" in message
        assert load_case_manifest(active.case_dir).artifacts == []
    finally:
        view.deleteLater()
        window.close()


def test_the_flag_control_needs_an_active_case(qapp) -> None:
    view = ResultView()
    try:
        view.show_result({"ok": True, "data": {"a": 1}})
        assert view.flag_evidence_btn.isEnabled() is False
        assert "no active case" in view.flag_evidence_btn.accessibleDescription().lower()

        view.set_case_active(True)
        assert view.flag_evidence_btn.isEnabled() is True

        view.set_case_active(False)
        assert view.flag_evidence_btn.isEnabled() is False
    finally:
        view.deleteLater()


def test_the_flag_payload_status_is_machine_filterable(qapp) -> None:
    view = ResultView()
    seen: list[dict[str, Any]] = []
    view.evidenceFlagged.connect(seen.append)
    try:
        view.show_result({"ok": True, "data": {"a": 1}})
        view._flag_current_evidence()
        assert seen
        assert seen[0]["status"] == "ok"
    finally:
        view.deleteLater()
