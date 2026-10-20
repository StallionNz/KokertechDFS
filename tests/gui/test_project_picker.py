"""GUI tests for project presets and safe workspace switching."""

from __future__ import annotations

import os

import pytest

pytestmark = pytest.mark.gui


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from kokertechdfs.presets import PROJECT_PRESETS, get_preset

_MODULES = [
    {"id": "credentials", "label": "Credentials", "actions": []},
    {"id": "apk", "label": "APK", "actions": []},
    {"id": "network", "label": "Network", "actions": []},
    {"id": "report", "label": "Report", "actions": []},
    {"id": "hidden", "label": "Hidden", "hidden": True, "actions": []},
]


def _catalog():
    return {"modules": list(_MODULES)}


class TestProjectPicker:
    def test_lists_all_presets_and_keeps_universal_selected_by_default(self, qapp):
        from kokertechdfs.ui.project_picker import ProjectPicker

        picker = ProjectPicker()
        try:
            assert picker.preset_list.count() == len(PROJECT_PRESETS)
            assert picker.selected_preset is not None
            assert picker.selected_preset.id == "universal"
            assert (
                picker.description_label.text()
                == "All public modules in one case-neutral workspace."
            )
            assert (
                "All public modules in one case-neutral workspace."
                in picker.preset_list.item(0).text()
            )
        finally:
            picker.close()

    def test_accept_returns_selected_preset(self, qapp):
        from kokertechdfs.ui.project_picker import ProjectPicker

        picker = ProjectPicker(current_preset_id="universal")
        try:
            picker.preset_list.setCurrentRow(2)
            picker._accept_selection()
            assert picker.result() == picker.DialogCode.Accepted
            assert picker.selected_preset is not None
            assert picker.selected_preset.id == PROJECT_PRESETS[2].id
        finally:
            picker.close()

    def test_cancel_does_not_select_new_preset(self, qapp):
        from kokertechdfs.ui.project_picker import ProjectPicker

        picker = ProjectPicker(current_preset_id="universal")
        try:
            picker.preset_list.setCurrentRow(1)
            picker.reject()
            assert picker.result() == picker.DialogCode.Rejected
        finally:
            picker.close()


class TestMainWindowProjectSwitch:
    def test_universal_is_default_and_preset_filters_grid(self, qapp):
        from kokertechdfs.ui.main_window import MainWindow

        window = MainWindow(catalog=_catalog())
        try:
            assert window._project_preset.id == "universal"
            assert len(window.get_grid()._cards) == 4
            assert window.switch_project(get_preset("apk-analysis"), case_choice="neutral") is True
            assert window._project_preset.id == "apk-analysis"
            assert [card.module_id for card in window.get_grid()._cards] == ["apk"]
            assert "APK & App Analysis" in window._header.project_label.text()
        finally:
            window.close()

    def test_open_popup_requires_confirmation_before_switch(self, qapp):
        from kokertechdfs.ui.main_window import MainWindow

        window = MainWindow(catalog=_catalog(), callback=lambda *_: {"ok": True})
        try:
            window._on_module_clicked("credentials")
            assert len(window.module_windows) == 1
            assert (
                window.switch_project(
                    get_preset("apk-analysis"),
                    confirm_close=lambda count: False,
                    case_choice="neutral",
                )
                is False
            )
            assert window._project_preset.id == "universal"
            assert len(window.module_windows) == 1

            assert (
                window.switch_project(
                    get_preset("apk-analysis"),
                    confirm_close=lambda count: count == 1,
                    case_choice="neutral",
                )
                is True
            )
            assert window._project_preset.id == "apk-analysis"
            assert len(window.module_windows) == 0
        finally:
            window.close()

    def test_switch_does_not_create_or_select_a_case(self, qapp):
        from kokertechdfs.ui.main_window import MainWindow

        window = MainWindow(catalog=_catalog())
        try:
            assert window.get_status_bar() is not None
            assert (
                window.switch_project(get_preset("network-wireless"), case_choice="neutral") is True
            )
            assert window.get_status_bar()._case_label.text() == "no case"
        finally:
            window.close()

    def test_ctrl_n_action_opens_picker(self, qapp, monkeypatch):
        from kokertechdfs.ui.main_window import MainWindow

        window = MainWindow(catalog=_catalog())
        opened = []
        monkeypatch.setattr(window, "open_project_picker", lambda: opened.append(True))
        try:
            window._new_project_action.trigger()
            assert opened == [True]
        finally:
            window.close()

    def test_new_project_button_opens_picker(self, qapp, monkeypatch):
        from kokertechdfs.ui.main_window import MainWindow
        from kokertechdfs.ui.project_picker import ProjectPicker

        window = MainWindow(catalog=_catalog())
        opened = []
        monkeypatch.setattr(
            ProjectPicker,
            "exec",
            lambda picker: opened.append(picker) or picker.DialogCode.Rejected,
        )
        try:
            window._header.new_project_button.click()
            assert len(opened) == 1
        finally:
            window.close()
