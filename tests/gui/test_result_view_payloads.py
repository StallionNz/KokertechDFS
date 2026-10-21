"""A completed action with no rows must not read as an action that never ran."""

from __future__ import annotations

import pytest

from kokertechdfs.ui.result_view import ResultView

pytestmark = pytest.mark.gui

_PLACEHOLDER = "Run an action to see results here."


def test_before_the_first_result_the_placeholder_is_shown(qapp) -> None:
    view = ResultView()
    try:
        assert view._tree_stack.currentWidget().text() == _PLACEHOLDER
    finally:
        view.deleteLater()


def test_completed_result_without_rows_is_not_the_unrun_placeholder(qapp) -> None:
    view = ResultView()
    try:
        view.show_result({"ok": True})
        text = view._tree_stack.currentWidget().text()
        assert text != _PLACEHOLDER
        assert "completed" in text.lower()
        assert view._empty_label.accessibleName() == "Completed with no rows"
    finally:
        view.deleteLater()


def test_a_new_run_restores_the_pre_action_placeholder(qapp) -> None:
    view = ResultView()
    try:
        view.show_result({"ok": True})
        view.clear()
        assert view._tree_stack.currentWidget().text() == _PLACEHOLDER
        assert view._empty_label.accessibleName() == "No data"
    finally:
        view.deleteLater()
