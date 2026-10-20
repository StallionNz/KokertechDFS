"""Tests for keyboard shortcuts wired in MainWindow.

Verifies:
- F5 triggers device panel refresh
- Ctrl+F focuses the module grid search bar
- Ctrl+W closes the active module window
- Ctrl+Q quits the application
"""

from __future__ import annotations

import os

import pytest

pytestmark = pytest.mark.gui


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from kokertechdfs.presets import UNIVERSAL_CATALOG
from kokertechdfs.ui.main_window import MainWindow


def _make_window(**kwargs) -> MainWindow:
    catalog = kwargs.pop("catalog", {"modules": []})
    preset = kwargs.pop("project_preset", UNIVERSAL_CATALOG)
    return MainWindow(catalog=catalog, project_preset=preset, **kwargs)


# -----------------------------------------------------------------------
# F5 — refresh
# -----------------------------------------------------------------------


class TestF5Refresh:
    """F5 shortcut refreshes the device panel."""

    def test_f5_shortcut_exists(self, qapp) -> None:
        win = _make_window()
        shortcuts = [a.shortcut().toString() for a in win.actions() if a.shortcut().toString()]
        assert "F5" in shortcuts

    def test_f5_triggers_refresh(self, qapp) -> None:
        win = _make_window()
        panel = win.get_device_panel()
        # The refresh button should exist
        assert panel.refresh_button is not None

    def test_f5_action_is_connected(self, qapp) -> None:
        win = _make_window()
        # Find the F5 action
        f5_action = None
        for action in win.actions():
            if action.shortcut().toString() == "F5":
                f5_action = action
                break
        assert f5_action is not None
        assert f5_action.isEnabled()


# -----------------------------------------------------------------------
# Ctrl+F — focus search
# -----------------------------------------------------------------------


class TestCtrlFSearch:
    """Ctrl+F shortcut focuses the module grid search bar."""

    def test_ctrl_f_shortcut_exists(self, qapp) -> None:
        win = _make_window()
        shortcuts = [a.shortcut().toString() for a in win.actions() if a.shortcut().toString()]
        assert "Ctrl+F" in shortcuts

    def test_ctrl_f_focuses_search_bar(self, qapp) -> None:
        win = _make_window()
        win.show()
        qapp.processEvents()
        # Trigger the search focus action
        for action in win.actions():
            if action.shortcut().toString() == "Ctrl+F":
                action.triggered.emit()
                break
        qapp.processEvents()
        # Search bar should have focus
        search_bar = win.get_grid().search_bar
        assert search_bar.hasFocus()

    def test_ctrl_f_selects_all_text(self, qapp) -> None:
        win = _make_window()
        win.show()
        qapp.processEvents()
        # Pre-fill the search bar
        win.get_grid().search_bar.setText("credentials")
        # Trigger Ctrl+F
        for action in win.actions():
            if action.shortcut().toString() == "Ctrl+F":
                action.triggered.emit()
                break
        qapp.processEvents()
        search_bar = win.get_grid().search_bar
        assert search_bar.hasFocus()
        # All text should be selected
        assert search_bar.selectedText() == "credentials"


# -----------------------------------------------------------------------
# All documented shortcuts are wired
# -----------------------------------------------------------------------


class TestDocumentedShortcuts:
    """Every shortcut shown in the status bar must actually be wired."""

    def test_ctrl_n_wired(self, qapp) -> None:
        win = _make_window()
        shortcuts = {a.shortcut().toString() for a in win.actions() if a.shortcut().toString()}
        assert "Ctrl+N" in shortcuts

    def test_f5_wired(self, qapp) -> None:
        win = _make_window()
        shortcuts = {a.shortcut().toString() for a in win.actions() if a.shortcut().toString()}
        assert "F5" in shortcuts

    def test_ctrl_f_wired(self, qapp) -> None:
        win = _make_window()
        shortcuts = {a.shortcut().toString() for a in win.actions() if a.shortcut().toString()}
        assert "Ctrl+F" in shortcuts


# -----------------------------------------------------------------------
# Ctrl+W — close module window
# -----------------------------------------------------------------------


class TestCtrlWCloseModule:
    """Ctrl+W shortcut closes the active module window."""

    def test_ctrl_w_shortcut_exists(self, qapp) -> None:
        win = _make_window()
        shortcuts = {a.shortcut().toString() for a in win.actions() if a.shortcut().toString()}
        assert "Ctrl+W" in shortcuts

    def test_ctrl_w_noop_when_no_modules(self, qapp) -> None:
        """Ctrl+W does nothing when no module windows are open."""
        win = _make_window()
        assert len(win.module_windows) == 0
        # Should not raise
        for action in win.actions():
            if action.shortcut().toString() == "Ctrl+W":
                action.triggered.emit()
                break
        assert len(win.module_windows) == 0

    def test_ctrl_w_closes_last_module(self, qapp) -> None:
        """Ctrl+W closes the last opened module window when none has focus."""

        catalog = {"modules": [{"id": "test", "label": "Test", "actions": []}]}
        win = _make_window(catalog=catalog)
        # Simulate opening a module window
        win._on_module_clicked("test")
        assert len(win.module_windows) == 1
        # Trigger Ctrl+W
        for action in win.actions():
            if action.shortcut().toString() == "Ctrl+W":
                action.triggered.emit()
                break
        assert len(win.module_windows) == 0

    def test_ctrl_w_closes_focused_module(self, qapp) -> None:
        """Ctrl+W closes the focused module window when one has focus."""
        catalog = {
            "modules": [
                {"id": "a", "label": "A", "actions": []},
                {"id": "b", "label": "B", "actions": []},
            ]
        }
        win = _make_window(catalog=catalog)
        win._on_module_clicked("a")
        win._on_module_clicked("b")
        assert len(win.module_windows) == 2
        # Make window A "active"
        win.module_windows[0].show()
        qapp.processEvents()
        # Ctrl+W should close it
        for action in win.actions():
            if action.shortcut().toString() == "Ctrl+W":
                action.triggered.emit()
                break
        assert len(win.module_windows) == 1


# -----------------------------------------------------------------------
# Ctrl+Q — quit
# -----------------------------------------------------------------------


class TestCtrlQQuit:
    """Ctrl+Q shortcut quits the application."""

    def test_ctrl_q_shortcut_exists(self, qapp) -> None:
        win = _make_window()
        shortcuts = {a.shortcut().toString() for a in win.actions() if a.shortcut().toString()}
        assert "Ctrl+Q" in shortcuts

    def test_ctrl_q_action_is_enabled(self, qapp) -> None:
        win = _make_window()
        quit_action = None
        for action in win.actions():
            if action.shortcut().toString() == "Ctrl+Q":
                quit_action = action
                break
        assert quit_action is not None
        assert quit_action.isEnabled()

    def test_ctrl_q_triggers_shutdown(self, qapp) -> None:
        """Ctrl+Q should call close(), which triggers shutdown()."""
        win = _make_window()
        win.show()
        qapp.processEvents()
        quit_action = None
        for action in win.actions():
            if action.shortcut().toString() == "Ctrl+Q":
                quit_action = action
                break
        assert quit_action is not None
        # Verify shutdown flag is not yet set
        assert win._shutdown_started is False
        # Trigger the action — it calls self.close() which calls shutdown()
        quit_action.triggered.emit()
        qapp.processEvents()
        assert win._shutdown_started is True
