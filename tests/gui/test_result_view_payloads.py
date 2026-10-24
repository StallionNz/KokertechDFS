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


def _tree_nodes(view) -> dict[tuple[str, ...], tuple[int, object]]:
    """Map each node's path to its row and the index of its parent.

    ``isRowHidden`` needs both, and the tree nests the payload under a root
    row, so a test cannot assume the data keys are top-level.
    """
    model = view.data_tree.model()
    nodes: dict[tuple[str, ...], tuple[int, object]] = {}

    def walk(item, parent_index, prefix: tuple[str, ...]) -> None:
        for row in range(item.rowCount()):
            key_item = item.child(row, 0)
            path = prefix + (key_item.text(),)
            nodes[path] = (row, parent_index)
            walk(key_item, key_item.index(), path)

    walk(model.invisibleRootItem(), view.data_tree.rootIndex(), ())
    return nodes


def test_the_filter_hides_tree_rows_without_a_match(qapp) -> None:
    """Typing in the filter must change the view the operator is looking at.

    ``show_result`` selects the tree, and the handler used to hide table rows
    only, so a search over a nested result appeared to do nothing (UI-5).
    """
    view = ResultView()
    try:
        view.show_result({"ok": True, "data": {"alpha": "one", "beta": {"gamma": "needle"}}})
        nodes = _tree_nodes(view)
        # The tree nests the payload under one root row; go through it rather
        # than assume the data keys sit at the top level.
        root_key = next(iter(nodes))[0]
        alpha_row, alpha_parent = nodes[(root_key, "alpha")]
        beta_row, beta_parent = nodes[(root_key, "beta")]

        view.search_filter.setText("needle")

        assert view.data_tree.isRowHidden(alpha_row, alpha_parent) is True
        # ``beta`` has no match of its own, but its child does: hiding it would
        # hide the only row the filter found.
        assert view.data_tree.isRowHidden(beta_row, beta_parent) is False

        view.search_filter.clear()
        assert view.data_tree.isRowHidden(alpha_row, alpha_parent) is False
        assert view.data_tree.isRowHidden(beta_row, beta_parent) is False
    finally:
        view.deleteLater()
