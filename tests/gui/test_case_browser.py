"""Tests for the Case Browser dialog."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kokertechdfs.ui.case_browser import CaseBrowserDialog

# Marks the whole module, so a class added without its own decorator is still
# deselected by `-m "not gui"`.
pytestmark = pytest.mark.gui

# -- Helpers ---------------------------------------------------------------


def _make_case(root: Path, case_id: str, title: str = "Test Case", examiner: str = "Agent") -> Path:
    """Create a minimal case workspace on disk."""
    case_dir = root / case_id
    case_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "case_id": case_id,
        "title": title,
        "examiner": examiner,
        "created_at_utc": "2026-08-25T10:00:00Z",
        "artifacts": [],
    }
    (case_dir / "case_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return case_dir


# -- Tests -----------------------------------------------------------------


@pytest.mark.gui
class TestCaseBrowserScan:
    """Test scanning of case directories."""

    def test_lists_cases(self, qapp, tmp_path: Path) -> None:
        """Cases in the root directory appear in the table."""
        _make_case(tmp_path, "CASE-0001", title="Alpha")
        _make_case(tmp_path, "CASE-0002", title="Bravo")

        dlg = CaseBrowserDialog(case_root=tmp_path)
        assert dlg._table.rowCount() == 2

    def test_empty_state(self, qapp, tmp_path: Path) -> None:
        """Empty directory shows the empty-state label."""
        dlg = CaseBrowserDialog(case_root=tmp_path)
        # In headless tests, parent isn't shown so isVisible() returns False.
        # Check the label's internal state instead.
        assert not dlg._empty_label.isHidden()
        assert dlg._table.isHidden()

    def test_ignores_non_case_dirs(self, qapp, tmp_path: Path) -> None:
        """Directories without case_manifest.json are skipped."""
        tmp_path / "not-a-case"  # doesn't have a manifest
        (tmp_path / "not-a-case").mkdir()
        _make_case(tmp_path, "CASE-0001")

        dlg = CaseBrowserDialog(case_root=tmp_path)
        assert dlg._table.rowCount() == 1

    def test_ignores_non_directories(self, qapp, tmp_path: Path) -> None:
        """Regular files in the root are ignored."""
        (tmp_path / "readme.txt").write_text("hello", encoding="utf-8")
        _make_case(tmp_path, "CASE-0001")

        dlg = CaseBrowserDialog(case_root=tmp_path)
        assert dlg._table.rowCount() == 1

    def test_ignores_malformed_manifest(self, qapp, tmp_path: Path) -> None:
        """Directories with invalid JSON manifests are skipped."""
        bad_dir = tmp_path / "CASE-BAD"
        bad_dir.mkdir()
        (bad_dir / "case_manifest.json").write_text("{invalid json", encoding="utf-8")
        _make_case(tmp_path, "CASE-0001")

        dlg = CaseBrowserDialog(case_root=tmp_path)
        assert dlg._table.rowCount() == 1


@pytest.mark.gui
class TestCaseBrowserSelection:
    """Test selecting a case."""

    def test_select_button_disabled_when_no_selection(self, qapp, tmp_path: Path) -> None:
        """The Select button is disabled with no table selection."""
        _make_case(tmp_path, "CASE-0001")
        dlg = CaseBrowserDialog(case_root=tmp_path)
        assert not dlg._select_btn.isEnabled()

    def test_select_returns_active_case(self, qapp, tmp_path: Path) -> None:
        """Clicking Select with a row selected sets selected_case."""
        case_dir = _make_case(tmp_path, "CASE-0001", title="Alpha")
        dlg = CaseBrowserDialog(case_root=tmp_path)

        # Select the first row
        dlg._table.selectRow(0)
        dlg._on_select()

        assert dlg.selected_case is not None
        assert dlg.selected_case.case_id == "CASE-0001"
        assert dlg.selected_case.label == "Alpha"
        assert dlg.selected_case.case_dir == case_dir

    def test_double_click_selects(self, qapp, tmp_path: Path) -> None:
        """Double-clicking a row selects the case."""
        _make_case(tmp_path, "CASE-0001", title="Alpha")
        dlg = CaseBrowserDialog(case_root=tmp_path)

        # Select the row first (double-click requires a selected row)
        dlg._table.selectRow(0)
        index = dlg._table.model().index(0, 0)
        dlg._table.doubleClicked.emit(index)

        assert dlg.selected_case is not None
        assert dlg.selected_case.case_id == "CASE-0001"

    def test_new_case_button_sets_create_new(self, qapp, tmp_path: Path) -> None:
        """Clicking New Case sets the create-new result state."""
        dlg = CaseBrowserDialog(case_root=tmp_path)
        assert dlg.create_new_requested is False

        dlg._on_new_case()

        assert dlg.create_new_requested is True
        assert dlg.selected_case is None

    def test_case_controls_have_accessible_names(self, qapp, tmp_path: Path) -> None:
        """Case selection controls expose descriptive accessible names."""
        dlg = CaseBrowserDialog(case_root=tmp_path)

        assert dlg._table.accessibleName() == "Existing case workspaces"
        assert dlg._select_btn.accessibleName() == "Open selected case"
        assert (
            dlg.findChild(type(dlg._select_btn), "refreshButton").accessibleName()
            == "Refresh case list"
        )
        assert (
            dlg.findChild(type(dlg._select_btn), "newCaseButton").accessibleName()
            == "Create a new case"
        )


@pytest.mark.gui
class TestCaseBrowserFolderBrowse:
    """folder_browse mode used by the case_dir field."""

    def test_folder_browse_shows_browse_button_and_hides_new_case(
        self, qapp, tmp_path: Path
    ) -> None:
        """Browse folders is offered; New Case is hidden in this mode."""
        dlg = CaseBrowserDialog(case_root=tmp_path, folder_browse=True)
        assert dlg.findChild(type(dlg._select_btn), "browseFoldersButton") is not None
        assert dlg.findChild(type(dlg._select_btn), "newCaseButton").isHidden()
        assert dlg.windowTitle() == "Select Case Directory"

    def test_normal_mode_keeps_new_case(self, qapp, tmp_path: Path) -> None:
        """Default mode still offers New Case and no Browse folders button."""
        dlg = CaseBrowserDialog(case_root=tmp_path)
        assert not dlg.findChild(type(dlg._select_btn), "newCaseButton").isHidden()
        assert dlg.findChild(type(dlg._select_btn), "browseFoldersButton") is None
        assert dlg.windowTitle() == "Case Browser"

    def test_browse_folders_sets_browsed_dir(self, qapp, monkeypatch, tmp_path: Path) -> None:
        """Picking a folder via Browse folders is returned as browsed_dir."""
        from PySide6.QtWidgets import QFileDialog

        target = tmp_path / "elsewhere"
        target.mkdir()
        monkeypatch.setattr(
            QFileDialog, "getExistingDirectory", staticmethod(lambda *_: str(target))
        )
        dlg = CaseBrowserDialog(case_root=tmp_path, folder_browse=True)
        assert dlg.browsed_dir is None

        dlg._on_browse_folders()

        assert dlg.browsed_dir == target
        assert dlg.selected_case is None

    def test_browse_folders_cancel_leaves_state(self, qapp, monkeypatch, tmp_path: Path) -> None:
        """Cancelling the folder dialog changes nothing."""
        from PySide6.QtWidgets import QFileDialog

        monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *_: ""))
        dlg = CaseBrowserDialog(case_root=tmp_path, folder_browse=True)
        dlg._on_browse_folders()
        assert dlg.browsed_dir is None

    def test_folder_browse_still_selects_cases(self, qapp, tmp_path: Path) -> None:
        """Selecting an existing case row works in folder-browse mode too."""
        _make_case(tmp_path, "CASE-0001", title="Alpha")
        dlg = CaseBrowserDialog(case_root=tmp_path, folder_browse=True)
        dlg._table.selectRow(0)
        dlg._on_select()
        assert dlg.selected_case is not None
        assert dlg.selected_case.case_id == "CASE-0001"
        assert dlg.browsed_dir is None


@pytest.mark.gui
class TestCaseBrowserRefresh:
    """Test refresh behavior."""

    def test_refresh_picks_up_new_cases(self, qapp, tmp_path: Path) -> None:
        """Re-scanning after adding a case shows the new case."""
        dlg = CaseBrowserDialog(case_root=tmp_path)
        assert dlg._table.rowCount() == 0

        # Create a case after dialog opened
        _make_case(tmp_path, "CASE-0001")
        dlg.refresh()
        assert dlg._table.rowCount() == 1

    def test_refresh_removes_deleted_cases(self, qapp, tmp_path: Path) -> None:
        """Re-scanning after deleting a case removes it."""
        case_dir = _make_case(tmp_path, "CASE-0001")
        dlg = CaseBrowserDialog(case_root=tmp_path)
        assert dlg._table.rowCount() == 1

        # Delete the case directory
        import shutil

        shutil.rmtree(case_dir)
        dlg.refresh()
        assert dlg._table.rowCount() == 0

    def test_nonexistent_root_handled(self, qapp, tmp_path: Path) -> None:
        """A non-existent case root does not crash."""
        nonexistent = tmp_path / "does-not-exist"
        dlg = CaseBrowserDialog(case_root=nonexistent)
        assert dlg._table.rowCount() == 0
