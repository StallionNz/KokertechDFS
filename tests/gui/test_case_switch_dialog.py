"""The case-switch dialog must not offer a Save it cannot honour.

Choosing Save used to fall through to the same close loop Discard used, so the
careful option lost the results anyway.  The dialog now offers Discard/Cancel
and says what will happen to open module windows.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from PySide6.QtWidgets import QMessageBox

from kokertechdfs.ui.case_context_dialog import ActiveCase
from kokertechdfs.ui.main_window import MainWindow

pytestmark = pytest.mark.gui


class _FakeCaseBrowser:
    DialogCode = SimpleNamespace(Accepted=1)

    selected_case: ActiveCase

    def __init__(self, parent: Any = None) -> None:
        self._parent = parent
        self._create_new = False

    def exec(self) -> int:
        return self.DialogCode.Accepted


@pytest.fixture
def window(qapp, tmp_path: Path, monkeypatch) -> MainWindow:
    browser = type(
        "_BrowserWithCase",
        (_FakeCaseBrowser,),
        {"selected_case": ActiveCase("CASE-NEXT", "Next", tmp_path / "next")},
    )
    monkeypatch.setattr("kokertechdfs.ui.case_browser.CaseBrowserDialog", browser)
    instance = MainWindow(
        catalog={"modules": []},
        active_case=ActiveCase("CASE-OLD", "Old", tmp_path / "old"),
        case_persistor=lambda _value: None,
    )
    yield instance
    instance.close()


def _capture_warning(monkeypatch, answer: QMessageBox.StandardButton) -> dict[str, Any]:
    seen: dict[str, Any] = {}

    def fake_warning(parent, title, text, buttons, *args):
        seen.update(title=title, text=text, buttons=buttons)
        return answer

    monkeypatch.setattr(QMessageBox, "warning", staticmethod(fake_warning))
    return seen


def test_case_switch_offers_no_save_button(window, monkeypatch) -> None:
    closed: list[bool] = []
    window._module_windows.append(SimpleNamespace(close=lambda: closed.append(True)))

    seen = _capture_warning(monkeypatch, QMessageBox.StandardButton.Discard)
    window._open_case_browser()

    assert seen["title"] == "Switch Case"
    assert not (seen["buttons"] & QMessageBox.StandardButton.Save)
    assert "closed" in seen["text"].lower()
    assert "discard" in seen["text"].lower()


def test_discard_closes_module_windows(window, monkeypatch) -> None:
    closed: list[bool] = []
    window._module_windows.append(SimpleNamespace(close=lambda: closed.append(True)))

    _capture_warning(monkeypatch, QMessageBox.StandardButton.Discard)
    window._open_case_browser()

    assert closed == [True]
    assert window._module_windows == []


def test_cancel_keeps_the_case_and_its_windows(window, monkeypatch) -> None:
    closed: list[bool] = []
    window._module_windows.append(SimpleNamespace(close=lambda: closed.append(True)))

    _capture_warning(monkeypatch, QMessageBox.StandardButton.Cancel)
    window._open_case_browser()

    assert closed == []
    assert window.active_case is not None
    assert window.active_case.case_id == "CASE-OLD"
