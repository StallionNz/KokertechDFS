"""A completed action with no rows must not read as an action that never ran."""

from __future__ import annotations

import time

import pytest

from kokertechdfs.theme.tokens import COLORS
from kokertechdfs.ui.result_view import _GRID_ROW_CAP, ResultView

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


def _bulk_result(count: int) -> dict:
    return {
        "ok": True,
        "data": {"records": [{"a": index, "b": str(index)} for index in range(count)]},
    }


def test_the_grid_is_capped_and_says_how_many_rows_it_hides(qapp) -> None:
    """The grid builds a bounded page, and says what it is not showing.

    One ``QTableWidgetItem`` per cell for a 50,000-row extraction froze the
    window after the action finished (PERF-4), so only the first page is built
    and the note above it names the page and the total.
    """
    view = ResultView()
    try:
        view.show_result(_bulk_result(50_000))
        view._switch_to_table_view()

        assert view.data_table.rowCount() == _GRID_ROW_CAP
        assert view.grid_cap_note.text() == "showing 500 of 50000 rows — export for all rows"
        assert view.grid_cap_note.isVisibleTo(view) is True
        # The rows the grid does not draw are still there for the export.
        assert view._tabular_records is not None
        assert len(view._tabular_records) == 50_000
    finally:
        view.deleteLater()


def test_a_short_result_shows_no_cap_note(qapp) -> None:
    """A result that fits says nothing about a cap it did not apply."""
    view = ResultView()
    try:
        view.show_result(_bulk_result(3))

        assert view.data_table.rowCount() == 3
        assert view.grid_cap_note.text() == ""
        assert view.grid_cap_note.isVisibleTo(view) is False
    finally:
        view.deleteLater()


def test_the_capped_grid_still_exports_every_row(qapp) -> None:
    """The cap bounds the widgets, not the payload the export writes.

    ``exports.export_result`` is handed the result dictionary, not the grid, so
    every record must still be reachable through the stored payload and through
    ``_tabular_records`` after the grid drew only its first page.
    """
    view = ResultView()
    try:
        view.show_result(_bulk_result(1_200))

        assert view.data_table.rowCount() == _GRID_ROW_CAP
        assert isinstance(view._current_data, dict)
        assert len(view._current_data["records"]) == 1_200
        assert view._tabular_records is not None
        assert len(view._tabular_records) == 1_200
    finally:
        view.deleteLater()


def test_the_filter_searches_rows_beyond_the_rendered_page(qapp) -> None:
    """A match past the cap is still found, and the grid draws its page.

    The grid renders 500 rows, so a filter that only hid drawn rows would report
    "no matches" for a record it never built a cell for (PERF-4).
    """
    view = ResultView()
    try:
        records = [
            {"a": index, "b": "needle" if index == 1_100 else "hay"} for index in range(1_200)
        ]
        view.show_result({"ok": True, "data": {"records": records}})
        assert view.data_table.rowCount() == _GRID_ROW_CAP

        view.search_filter.setText("needle")

        assert view.data_table.rowCount() == 1
        assert view.data_table.item(0, 0).text() == "1100"
        # All matches fit, so nothing is hidden and the note goes away.
        assert view.grid_cap_note.isVisibleTo(view) is False

        view.search_filter.clear()
        assert view.data_table.rowCount() == _GRID_ROW_CAP
        assert view.grid_cap_note.isVisibleTo(view) is True
    finally:
        view.deleteLater()


def test_the_tree_renders_one_page_and_says_how_many_it_hides(qapp) -> None:
    """The tree is a view too: 50,000 child rows built 400,000 items before.

    The grid was capped and ``show_result`` still took ~18 s, because the tree
    expanded every record next to it (PERF-4). The page is bounded like the
    grid's, and the last row names what it left for the export.
    """
    view = ResultView()
    try:
        view.show_result(_bulk_result(1_200))

        records_item = view.data_tree.model().invisibleRootItem().child(0, 0).child(0, 0)
        assert records_item.text() == "records"
        assert records_item.rowCount() == _GRID_ROW_CAP + 1
        assert records_item.child(_GRID_ROW_CAP, 0).text() == "export for all rows"
        assert records_item.child(_GRID_ROW_CAP, 1).text() == "700 more rows"
    finally:
        view.deleteLater()


def test_the_hex_inspector_is_bounded_and_says_so(qapp) -> None:
    """54 MB of JSON built a 54-million-character document for a short panel."""
    view = ResultView()
    try:
        view.show_result(_bulk_result(50_000))

        text = view.hex_view.toPlainText()
        assert len(text) < 200_000
        assert "truncated at 16384 bytes — export for the full record" in text
    finally:
        view.deleteLater()


def test_a_huge_result_renders_inside_the_budget(qapp) -> None:
    """The freeze is the defect; a bounded page is only the means (PERF-4)."""
    view = ResultView()
    try:
        started = time.monotonic()
        view.show_result(_bulk_result(50_000))
        elapsed = time.monotonic() - started

        assert elapsed < 5.0, f"show_result took {elapsed:.1f}s for 50,000 rows"
    finally:
        view.deleteLater()


def test_clear_removes_the_cap_note(qapp) -> None:
    """A new run starts without the previous result's row count."""
    view = ResultView()
    try:
        view.show_result(_bulk_result(600))
        assert view.grid_cap_note.text() != ""

        view.clear()

        assert view.grid_cap_note.text() == ""
        assert view.grid_cap_note.isVisibleTo(view) is False
    finally:
        view.deleteLater()


# ---------------------------------------------------------------------------
# A vulnerable-but-no-access row is a finding, not a failed action
# ---------------------------------------------------------------------------

_FINDING_SENTENCE = "AA:BB:CC:DD:EE:FF is vulnerable to CVE-2017-0781 — no access was obtained."


def _bluetooth_finding_result() -> dict:
    return {
        "ok": True,
        "message": _FINDING_SENTENCE,
        "data": {
            "vector": "bluetooth",
            "target": "AA:BB:CC:DD:EE:FF",
            "results": [
                {
                    "exploit_cve": "CVE-2017-0781",
                    "target_id": "AA:BB:CC:DD:EE:FF",
                    "success": False,
                    "access_level": "none",
                    "shell_access": False,
                    "root_access": False,
                    "outcome": "finding",
                    "summary": _FINDING_SENTENCE,
                }
            ],
        },
    }


def test_a_vulnerable_but_no_access_row_is_shown_as_a_finding(qapp) -> None:
    """`success: false` under a detection is the defect: it read as a failed run."""
    view = ResultView()
    try:
        view.show_result(_bluetooth_finding_result())

        assert view.finding_note.isVisibleTo(view) is True
        assert _FINDING_SENTENCE in view.finding_note.text()
        assert view.banner.text().lower().startswith("finding")
        assert COLORS["warning"] in view.banner.styleSheet()
        # The check ran, so its result is still exportable evidence.
        assert view.export_buttons["json"].isEnabled() is True
    finally:
        view.deleteLater()


def test_a_run_without_a_finding_leaves_the_finding_row_hidden(qapp) -> None:
    view = ResultView()
    try:
        view.show_result({"ok": False, "error": "socket closed"})

        assert view.finding_note.isVisibleTo(view) is False
        assert view.finding_note.text() == ""
        assert view.banner.text() == "socket closed"
    finally:
        view.deleteLater()


def test_clear_resets_the_finding_row(qapp) -> None:
    view = ResultView()
    try:
        view.show_result(_bluetooth_finding_result())
        view.clear()

        assert view.finding_note.isVisibleTo(view) is False
        assert view.finding_note.text() == ""
    finally:
        view.deleteLater()
