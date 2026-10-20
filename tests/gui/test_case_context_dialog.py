"""Tests for prompted case context when entering project presets."""

from __future__ import annotations

import os

import pytest

pytestmark = pytest.mark.gui


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from kokertechdfs.presets import get_preset
from kokertechdfs.ui.case_context_dialog import ActiveCase, CaseContextChoice, CaseContextDialog

_MODULES = [
    {"id": "credentials", "label": "Credentials", "actions": []},
    {"id": "apk", "label": "APK", "actions": []},
]


def _window(**kwargs):
    from kokertechdfs.ui.main_window import MainWindow

    return MainWindow(catalog={"modules": list(_MODULES)}, **kwargs)


class TestCaseContextDialog:
    def test_active_case_variant_has_three_choices_and_label_fallback(self, qapp):
        dialog = CaseContextDialog(
            get_preset("apk-analysis"),
            ActiveCase("CASE-001", ""),
        )
        try:
            assert dialog.findChild(QPushButton, "reuseCaseButton") is not None
            assert dialog.findChild(QPushButton, "createCaseButton") is not None
            assert dialog.findChild(QPushButton, "neutralCaseButton") is not None
            summary = dialog.findChild(QLabel, "caseSummaryLabel")
            assert summary is not None
            assert "CASE-001 — CASE-001" in summary.text()
        finally:
            dialog.close()

    def test_no_case_variant_omits_reuse(self, qapp):
        dialog = CaseContextDialog(get_preset("apk-analysis"))
        try:
            assert dialog.findChild(QPushButton, "reuseCaseButton") is None
            assert dialog.findChild(QPushButton, "createCaseButton") is not None
            assert dialog.findChild(QPushButton, "neutralCaseButton") is not None
            summary = dialog.findChild(QLabel, "caseSummaryLabel")
            assert summary is not None
            assert "No active case is selected." in summary.text()
        finally:
            dialog.close()

    def test_button_choice_accepts_dialog(self, qapp):
        dialog = CaseContextDialog(get_preset("apk-analysis"))
        try:
            neutral = dialog.findChild(QPushButton, "neutralCaseButton")
            assert neutral is not None
            neutral.click()
            assert dialog.result() == dialog.DialogCode.Accepted
            assert dialog.choice == CaseContextChoice.NEUTRAL
        finally:
            dialog.close()

    def test_cancel_leaves_choice_empty(self, qapp):
        dialog = CaseContextDialog(get_preset("apk-analysis"))
        try:
            dialog.reject()
            assert dialog.result() == dialog.DialogCode.Rejected
            assert dialog.choice is None
        finally:
            dialog.close()

    def test_escape_rejects_without_a_choice(self, qapp):
        dialog = CaseContextDialog(get_preset("apk-analysis"))
        try:
            QTest.keyClick(dialog, Qt.Key.Key_Escape)
            assert dialog.result() == dialog.DialogCode.Rejected
            assert dialog.choice is None
        finally:
            dialog.close()


class TestCaseContextSwitch:
    def test_reuse_keeps_active_case(self, qapp):
        active = ActiveCase("CASE-001", "Investigation")
        window = _window(active_case=active)
        try:
            assert (
                window.switch_project(
                    get_preset("apk-analysis"), case_choice=CaseContextChoice.REUSE
                )
                is True
            )
            assert window.active_case == active
        finally:
            window.close()

    def test_create_uses_explicit_creator_only(self, qapp):
        created = ActiveCase("CASE-002", "New case")
        calls = []
        window = _window(case_creator=lambda: calls.append(True) or created)
        try:
            assert (
                window.switch_project(
                    get_preset("apk-analysis"), case_choice=CaseContextChoice.CREATE
                )
                is True
            )
            assert calls == [True]
            assert window.active_case == created
        finally:
            window.close()

    def test_engine_case_creator_attaches_created_workspace(self, qapp, tmp_path):
        from kokertechdfs.case_flow import create_case_creator

        creator = create_case_creator(
            base_dir=tmp_path,
            examiner="GUI Examiner",
            title="Created from preset",
            id_factory=lambda: "CASE-GUI-001",
        )
        window = _window(case_creator=creator)
        try:
            assert (
                window.switch_project(
                    get_preset("apk-analysis"), case_choice=CaseContextChoice.CREATE
                )
                is True
            )
            assert window.active_case is not None
            assert window.active_case.case_id == "CASE-GUI-001"
            assert window.active_case.case_dir == tmp_path / "CASE-GUI-001"
            assert (tmp_path / "CASE-GUI-001" / "case_manifest.json").exists()
            assert "CASE-GUI-001" in window.get_status_bar()._case_label.text()
        finally:
            window.close()

    def test_create_callback_failure_fails_closed(self, qapp):
        window = _window(case_creator=lambda: (_ for _ in ()).throw(RuntimeError("rejected")))
        try:
            assert (
                window.switch_project(
                    get_preset("apk-analysis"), case_choice=CaseContextChoice.CREATE
                )
                is False
            )
            assert window._project_preset.id == "universal"
            assert window.active_case is None
            assert "Case creation failed" in window.get_status_bar()._msg_label.text()
        finally:
            window.close()

    def test_create_without_creator_fails_closed(self, qapp):
        window = _window()
        try:
            assert (
                window.switch_project(
                    get_preset("apk-analysis"), case_choice=CaseContextChoice.CREATE
                )
                is False
            )
            assert window._project_preset.id == "universal"
            assert window.active_case is None
        finally:
            window.close()

    def test_modal_choice_is_used_by_main_window(self, qapp, monkeypatch):

        window = _window(active_case=ActiveCase("CASE-001", "Existing"))
        monkeypatch.setattr(
            "kokertechdfs.ui.main_window.CaseContextDialog.exec",
            lambda dialog: dialog._accept(CaseContextChoice.NEUTRAL) or dialog.DialogCode.Accepted,
        )
        try:
            assert window.switch_project(get_preset("apk-analysis")) is True
            assert window.active_case is None
        finally:
            window.close()

    def test_neutral_does_not_call_creator_or_create_case(self, qapp):
        calls = []
        window = _window(
            active_case=ActiveCase("CASE-001", "Existing"),
            case_creator=lambda: calls.append(True) or ActiveCase("CASE-002", "Created"),
        )
        try:
            assert (
                window.switch_project(
                    get_preset("apk-analysis"), case_choice=CaseContextChoice.NEUTRAL
                )
                is True
            )
            assert calls == []
            assert window.active_case is None
        finally:
            window.close()
