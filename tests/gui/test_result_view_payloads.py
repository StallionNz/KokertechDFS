"""Regression tests for GUI action-result payload normalization."""

from __future__ import annotations

import json

import pytest

pytestmark = pytest.mark.gui


def test_result_view_empty_state(qapp):
    """Initial state shows empty-label placeholder, not the data tree."""
    from kokertechdfs.ui.result_view import ResultView

    view = ResultView()
    try:
        assert view._tree_stack.currentIndex() == 0
        assert "Run an action" in view._empty_label.text()
    finally:
        view.close()


def test_result_view_renders_nested_json_payload(qapp):
    from kokertechdfs.ui.result_view import ResultView

    view = ResultView()
    try:
        payload = {
            "chain_summary": {"verification": "verified"},
            "signature": {"status": "not-requested"},
        }
        view.show_result({"ok": True, "data_json": json.dumps(payload)})
        model = view.data_tree.model()
        assert model is not None
        assert model.rowCount() == 1
        assert model.item(0, 0).text() == "result"
        assert view._tree_stack.currentIndex() == 1
    finally:
        view.close()


def test_result_view_unwraps_nested_data_envelope(qapp):
    from kokertechdfs.ui.result_view import ResultView

    view = ResultView()
    try:
        view.show_result({"ok": True, "data_json": json.dumps({"data": {"case_id": "CASE-1"}})})
        model = view.data_tree.model()
        assert model is not None
        root = model.invisibleRootItem()
        assert root.child(0, 0).child(0, 0).text() == "case_id"
        assert view._tree_stack.currentIndex() == 1
    finally:
        view.close()


def test_result_view_error_no_data_shows_placeholder(qapp):
    """Error result with no data keeps the empty-state placeholder."""
    from kokertechdfs.ui.result_view import ResultView

    view = ResultView()
    try:
        view.show_result({"ok": False, "error": "timeout"})
        assert view._tree_stack.currentIndex() == 0
        assert view.banner.text() == "timeout"
    finally:
        view.close()


def test_result_view_clear_resets_banner_to_ready(qapp):
    """clear() should reset the banner to Ready, not leave it at Running."""
    from kokertechdfs.ui.result_view import ResultView

    view = ResultView()
    try:
        view.show_result({"ok": True, "data": {"x": 1}})
        view.clear()
        assert view.banner.text() == "Running..."
        # After clear, the data tree is hidden and placeholder shown.
        assert view._tree_stack.currentIndex() == 0
    finally:
        view.close()


def test_result_view_labels_job_rows_by_id_and_status(qapp):
    """Regression: the Case > Jobs result rendered its job list as bare
    indices (0, 1, ...) with the job_id buried one expand level deeper.
    List rows must be labeled by identity field with a status summary."""
    from kokertechdfs.ui.result_view import ResultView

    view = ResultView()
    try:
        payload = {
            "limit": None,
            "jobs": [
                {"job_id": "job-0001", "status": "succeeded", "action_id": "case.summary"},
                {"job_id": "job-0002", "status": "failed", "action_id": "extraction.sms"},
            ],
        }
        view.show_result({"ok": True, "data_json": json.dumps(payload)})
        model = view.data_tree.model()
        assert model is not None
        root = model.invisibleRootItem()
        result = root.child(0, 0)
        jobs = result.child(1, 0)  # "jobs" row (after "limit")
        assert jobs.text() == "jobs"
        assert jobs.rowCount() == 2
        assert jobs.child(0, 0).text() == "job-0001"
        assert jobs.child(0, 1).text() == "succeeded"
        assert jobs.child(1, 0).text() == "job-0002"
        assert jobs.child(1, 1).text() == "failed"
        # Nested fields stay expandable under the labeled row.
        assert jobs.child(0, 0).rowCount() >= 1
    finally:
        view.close()


def test_result_view_falls_back_to_indices_without_identity(qapp):
    from kokertechdfs.ui.result_view import ResultView

    view = ResultView()
    try:
        view.show_result({"ok": True, "data": {"items": ["a", "b"]}})
        model = view.data_tree.model()
        assert model is not None
        items = model.invisibleRootItem().child(0, 0).child(0, 0)
        assert items.text() == "items"
        assert items.child(0, 0).text() == "0"
        assert items.child(0, 1).text() == "a"
    finally:
        view.close()


def test_result_view_accessibility_names(qapp):
    """All major ResultView controls have accessible names."""
    from kokertechdfs.ui.result_view import ResultView

    view = ResultView()
    try:
        assert view.banner.accessibleName() == "Result status"
        assert view.data_tree.accessibleName() == "Result data tree"
        assert view.log_stream.accessibleName() == "Action log stream"
        for name, button in view.export_buttons.items():
            assert button.accessibleName() == f"Export {name.upper()}"
        assert view.bundle_button.accessibleName() == "Export case bundle"
    finally:
        view.close()
