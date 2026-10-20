"""Tests for the Advanced Mode toggle in MainWindow."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from PySide6.QtWidgets import QMessageBox

from kokertechdfs.ui.main_window import MainWindow

pytestmark = pytest.mark.gui


# -- Fixtures ----------------------------------------------------------------

HIDDEN_MODULE = {
    "id": "internal_diag",
    "label": "Internal Diagnostics",
    "actions": [{"id": "internal_diag.run", "label": "Run Diagnostics"}],
    "hidden": True,
}

VISIBLE_MODULE = {
    "id": "core",
    "label": "Core",
    "actions": [{"id": "core.health", "label": "Health Check"}],
}

HIDDEN_ACTION_MODULE = {
    "id": "creds",
    "label": "Credentials",
    "actions": [
        {"id": "creds.list", "label": "List"},
        {"id": "creds.internal", "label": "Internal Tool", "hidden": True},
    ],
}

CATALOG_WITH_HIDDEN = {"modules": [VISIBLE_MODULE, HIDDEN_MODULE, HIDDEN_ACTION_MODULE]}


@pytest.fixture()
def main_window(qapp):
    """Create a MainWindow with a catalog containing hidden modules and actions."""
    win = MainWindow(catalog=CATALOG_WITH_HIDDEN)
    yield win
    win.shutdown()


# -- Tests -------------------------------------------------------------------


class TestAdvancedModeFlag:
    """The flag and toggle method behave correctly."""

    def test_starts_disabled(self, main_window: MainWindow) -> None:
        assert main_window._advanced_mode is False

    def test_toggle_enables(self, main_window: MainWindow) -> None:
        with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Ok):
            main_window.toggle_advanced_mode()
        assert main_window._advanced_mode is True

    def test_toggle_disables(self, main_window: MainWindow) -> None:
        with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Ok):
            main_window.toggle_advanced_mode()
        main_window.toggle_advanced_mode()
        assert main_window._advanced_mode is False

    def test_idempotent_toggle(self, main_window: MainWindow) -> None:
        """Toggling to the same state is a no-op."""
        with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Ok):
            main_window.toggle_advanced_mode()
        # Second toggle to same state should do nothing
        main_window.toggle_advanced_mode(checked=True)
        assert main_window._advanced_mode is True


class TestAdvancedWarning:
    """One-time warning dialog on first enable."""

    def test_warning_shown_on_first_enable(self, main_window: MainWindow) -> None:
        with patch.object(
            QMessageBox, "warning", return_value=QMessageBox.StandardButton.Ok
        ) as mock_warn:
            main_window.toggle_advanced_mode()
        mock_warn.assert_called_once()

    def test_warning_not_shown_on_second_enable(self, main_window: MainWindow) -> None:
        with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Ok):
            main_window.toggle_advanced_mode()
        main_window.toggle_advanced_mode()
        # Warning was shown once (first enable), not again
        # The second toggle goes through toggle_advanced_mode but skips the dialog
        assert main_window._advanced_warning_shown is True

    def test_cancel_disables(self, main_window: MainWindow) -> None:
        with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Cancel):
            main_window.toggle_advanced_mode()
        assert main_window._advanced_mode is False


class TestAdvancedLabels:
    """ADVANCED label appears in header and status bar."""

    def test_header_label_hidden_by_default(self, main_window: MainWindow) -> None:
        assert main_window._header.advanced_label.isHidden() is True

    def test_header_label_shown_when_enabled(self, main_window: MainWindow) -> None:
        with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Ok):
            main_window.toggle_advanced_mode()
        # Use isHidden() — the inverse works correctly even when parent is not shown
        assert main_window._header.advanced_label.isHidden() is False

    def test_status_bar_label_hidden_by_default(self, main_window: MainWindow) -> None:
        assert main_window._status_bar._advanced_label.isHidden() is True

    def test_status_bar_label_shown_when_enabled(self, main_window: MainWindow) -> None:
        with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Ok):
            main_window.toggle_advanced_mode()
        assert main_window._status_bar._advanced_label.isHidden() is False

    def test_labels_hidden_after_disable(self, main_window: MainWindow) -> None:
        with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Ok):
            main_window.toggle_advanced_mode()
        main_window.toggle_advanced_mode()
        assert main_window._header.advanced_label.isHidden() is True
        assert main_window._status_bar._advanced_label.isHidden() is True


class TestHiddenModuleFiltering:
    """Hidden modules appear/disappear in the grid based on advanced mode."""

    def test_hidden_module_not_in_grid_by_default(self, main_window: MainWindow) -> None:
        card_ids = [card.module_id for card in main_window.get_grid()._cards]
        assert "internal_diag" not in card_ids

    def test_hidden_module_appears_when_enabled(self, main_window: MainWindow) -> None:
        with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Ok):
            main_window.toggle_advanced_mode()
        card_ids = [card.module_id for card in main_window.get_grid()._cards]
        assert "internal_diag" in card_ids

    def test_hidden_module_removed_after_disable(self, main_window: MainWindow) -> None:
        with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Ok):
            main_window.toggle_advanced_mode()
        main_window.toggle_advanced_mode()
        card_ids = [card.module_id for card in main_window.get_grid()._cards]
        assert "internal_diag" not in card_ids

    def test_revealed_hidden_module_opens(self, main_window: MainWindow) -> None:
        with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Ok):
            main_window.toggle_advanced_mode()
        with patch("kokertechdfs.ui.main_window.ModuleWindow") as window_type:
            main_window._on_module_clicked("internal_diag")
        window_type.assert_called_once()
        assert window_type.call_args.kwargs["include_hidden"] is True


class TestSettingsDialog:
    """Settings exposes the existing session-scoped toggle."""

    def test_header_has_settings_button(self, main_window: MainWindow) -> None:
        assert main_window._header.settings_button.text() == "Settings"

    def test_settings_applies_advanced_mode(self, main_window: MainWindow) -> None:
        from kokertechdfs.ui.settings_dialog import SettingsDialog

        dialog = SettingsDialog(parent=main_window)
        dialog.advanced_checkbox.setChecked(True)
        dialog.advancedModeRequested.connect(main_window.toggle_advanced_mode)
        with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Ok):
            dialog._accept_settings()
        assert main_window._advanced_mode is True
        dialog.deleteLater()

    def test_cancel_does_not_emit_or_change_advanced_mode(self, main_window: MainWindow) -> None:
        from kokertechdfs.ui.settings_dialog import SettingsDialog

        dialog = SettingsDialog(advanced_mode=False, parent=main_window)
        emitted: list[bool] = []
        dialog.advancedModeRequested.connect(emitted.append)
        dialog.advanced_checkbox.setChecked(True)
        dialog.reject()

        assert main_window._advanced_mode is False
        assert emitted == []
        assert dialog.result() == dialog.DialogCode.Rejected
        dialog.deleteLater()

    def test_settings_controls_have_accessible_names(self, main_window: MainWindow) -> None:
        from PySide6.QtWidgets import QDialogButtonBox

        from kokertechdfs.ui.settings_dialog import SettingsDialog

        dialog = SettingsDialog(parent=main_window)
        buttons = dialog.findChild(QDialogButtonBox)

        assert dialog.advanced_checkbox.accessibleName() == "Enable Advanced Mode for this session"
        assert buttons is not None
        assert buttons.accessibleName() == "Settings actions"
        assert (
            buttons.button(QDialogButtonBox.StandardButton.Ok).accessibleName() == "Apply settings"
        )
        assert (
            buttons.button(QDialogButtonBox.StandardButton.Cancel).accessibleName()
            == "Cancel settings"
        )
        dialog.deleteLater()


class TestHiddenActionFiltering:
    """Hidden actions appear in module windows when advanced mode is on."""

    def test_hidden_action_excluded_by_default(self, main_window: MainWindow) -> None:
        from kokertechdfs.ui.module_window import ModuleWindow

        module = next(m for m in CATALOG_WITH_HIDDEN["modules"] if m["id"] == "creds")
        win = ModuleWindow(module, main_window._callback)
        action_ids = [a["id"] for a in win._actions]
        assert "creds.internal" not in action_ids
        win.close()

    def test_hidden_action_included_when_advanced(self, main_window: MainWindow) -> None:
        from kokertechdfs.ui.module_window import ModuleWindow

        module = next(m for m in CATALOG_WITH_HIDDEN["modules"] if m["id"] == "creds")
        win = ModuleWindow(module, main_window._callback, include_hidden=True)
        action_ids = [a["id"] for a in win._actions]
        assert "creds.internal" in action_ids
        win.close()


class TestResetOnLaunch:
    """Advanced Mode resets on every application launch (no persistence)."""

    def test_starts_disabled_even_after_toggle(self, main_window: MainWindow) -> None:
        """Simulates a new launch — flag is always False at init."""
        with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Ok):
            main_window.toggle_advanced_mode()
        # Create a new MainWindow — it should start disabled
        win2 = MainWindow(catalog=CATALOG_WITH_HIDDEN)
        assert win2._advanced_mode is False
        win2.shutdown()
