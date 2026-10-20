"""Tests for Demo Case safety: demo results never attach to live cases.

Verifies that when demo mode is active:
1. case_id and case_dir are stripped from action params
2. Demo exports go to a separate demo-exports directory, not the live case
3. Case creation/attachment is blocked in MainWindow
4. A safety banner appears in module windows
"""

from __future__ import annotations

import threading
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from PySide6.QtWidgets import QMessageBox

from kokertechdfs.presets import UNIVERSAL_CATALOG
from kokertechdfs.ui.case_context_dialog import ActiveCase
from kokertechdfs.ui.main_window import MainWindow
from kokertechdfs.ui.module_window import ModuleWindow

pytestmark = pytest.mark.gui


# -- Fixtures ----------------------------------------------------------------

SAMPLE_MODULE = {
    "id": "core",
    "label": "Core",
    "actions": [
        {
            "id": "core.extract",
            "label": "Extract Data",
            "fields": [{"key": "path", "label": "Path", "kind": "text", "required": True}],
        }
    ],
}

CATALOG = {"modules": [SAMPLE_MODULE]}


@pytest.fixture()
def main_window(qapp):
    """Create a MainWindow with a simple catalog."""
    win = MainWindow(catalog=CATALOG)
    yield win
    win.shutdown()


def _enter_demo(main_window: MainWindow) -> None:
    """Programmatically enter demo mode on the device panel."""
    with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
        main_window._device_panel._enter_demo_mode()


def _make_active_case() -> ActiveCase:
    return ActiveCase(case_id="CASE-DEADBEEF", label="Test Case", case_dir=Path("/tmp/case"))


# -- Case param stripping ----------------------------------------------------


class TestDemoStripsCaseParams:
    """ModuleWindow.run_selected() must not inject case_id/case_dir in demo mode."""

    def _make_window(self, main_window, *, demo=False, case_id=None, case_dir=None):
        """Create a ModuleWindow with a mock scheduler to capture params."""
        module = CATALOG["modules"][0]
        window = ModuleWindow(
            module,
            main_window._callback,
            case_id=case_id,
            case_dir=case_dir,
        )
        if demo:
            window.set_demo_mode(True)

        # Replace enqueue to capture params without running the action
        captured: list[dict] = []
        done_event = threading.Event()
        done_event.set()  # complete immediately

        def fake_enqueue(action_id, params, target_key=None):
            captured.append(dict(params))
            return done_event

        window._scheduler.enqueue = fake_enqueue
        window._captured = captured
        return window

    def test_demo_mode_strips_case_id(self, main_window: MainWindow) -> None:
        """In demo mode, case_id is absent from action params."""
        _enter_demo(main_window)
        window = self._make_window(
            main_window, demo=True, case_id="CASE-DEADBEEF", case_dir="/tmp/case"
        )

        # Fill the required field via the control widget
        window._form._controls[0].control.setText("/some/path")
        window.run_selected()

        assert len(window._captured) == 1
        assert "case_id" not in window._captured[0], "case_id must be stripped in demo mode"
        assert "case_dir" not in window._captured[0], "case_dir must be stripped in demo mode"
        window.close()

    def test_demo_mode_strips_case_dir(self, main_window: MainWindow) -> None:
        """In demo mode, case_dir is absent from action params."""
        _enter_demo(main_window)
        window = self._make_window(main_window, demo=True, case_id="CASE-001", case_dir="/tmp/case")

        window._form._controls[0].control.setText("/some/path")
        window.run_selected()

        assert "case_dir" not in window._captured[0]
        window.close()

    def test_normal_mode_keeps_case_id(self, main_window: MainWindow) -> None:
        """In normal mode, case_id is injected into action params."""
        window = self._make_window(
            main_window, demo=False, case_id="CASE-DEADBEEF", case_dir="/tmp/case"
        )

        window._form._controls[0].control.setText("/some/path")
        window.run_selected()

        assert len(window._captured) == 1
        assert window._captured[0].get("case_id") == "CASE-DEADBEEF"
        assert window._captured[0].get("case_dir") == "/tmp/case"
        window.close()

    def test_demo_mode_still_injects_device_serial(self, main_window: MainWindow) -> None:
        """Demo mode strips case params but keeps device serial."""
        _enter_demo(main_window)
        window = self._make_window(main_window, demo=True, case_id="CASE-001", case_dir="/tmp/case")
        window.set_device_serial("emulator-5554")

        window._form._controls[0].control.setText("/some/path")
        window.run_selected()

        assert window._captured[0].get("serial") == "emulator-5554"
        assert window._captured[0].get("device") == "emulator-5554"
        assert "case_id" not in window._captured[0]
        window.close()


# -- Export directory isolation -----------------------------------------------


class TestDemoExportIsolation:
    """Demo exports go to demo-exports/, never to the live case directory."""

    def test_demo_export_routed_to_demo_dir(self, tmp_path: Path) -> None:
        from kokertechdfs.exports import export_result

        case_dir = tmp_path / "cases" / "CASE-001"
        case_dir.mkdir(parents=True)

        result = {"ok": True, "data": {"key": "value"}}
        outcome = export_result(
            result,
            "json",
            case_id="CASE-001",
            case_dir=str(case_dir),
            filename_stem="core",
            demo=True,
        )

        output = Path(outcome["output"])
        # Must NOT be inside the case directory
        assert not str(output).startswith(str(case_dir)), (
            f"Demo export landed inside live case: {output}"
        )
        # Must be in demo-exports
        assert "demo-exports" in str(output), f"Demo export not in demo-exports directory: {output}"
        assert output.name.startswith("DEMO_core_")

    def test_normal_export_routed_to_case_dir(self, tmp_path: Path) -> None:
        from kokertechdfs.exports import export_result

        case_dir = tmp_path / "cases" / "CASE-001"
        case_dir.mkdir(parents=True)

        result = {"ok": True, "data": {"key": "value"}}
        outcome = export_result(
            result,
            "json",
            case_id="CASE-001",
            case_dir=str(case_dir),
            filename_stem="core",
            demo=False,
        )

        output = Path(outcome["output"])
        # Must be inside the case's exports/ subfolder
        assert str(output).startswith(str(case_dir / "exports")), (
            f"Normal export not in case exports/: {output}"
        )

    def test_demo_export_ignores_output_dir_arg(self, tmp_path: Path) -> None:
        """Even if output_dir is passed, demo mode overrides it."""
        from kokertechdfs.exports import export_result

        result = {"ok": True, "data": {}}
        outcome = export_result(
            result,
            "json",
            output_dir=str(tmp_path / "wrong_dir"),
            filename_stem="core",
            demo=True,
        )

        output = Path(outcome["output"])
        assert "demo-exports" in str(output)
        assert not str(output).startswith(str(tmp_path / "wrong_dir"))

    def test_demo_export_dir_created_automatically(self, tmp_path: Path, monkeypatch) -> None:
        """The demo-exports directory is created if it doesn't exist."""
        from kokertechdfs import exports as exports_mod
        from kokertechdfs.exports import export_result

        demo_dir = tmp_path / "demo-exports"
        monkeypatch.setattr(exports_mod, "_demo_export_dir", lambda: demo_dir)

        result = {"ok": True, "data": {}}
        outcome = export_result(
            result,
            "json",
            filename_stem="test",
            demo=True,
        )

        assert Path(outcome["output"]).parent == demo_dir
        assert demo_dir.is_dir()


# -- Case attachment blocked in MainWindow -----------------------------------


class TestDemoBlocksCaseOperations:
    """MainWindow blocks case creation/attachment while demo mode is active."""

    def test_set_active_case_blocked_in_demo(self, main_window: MainWindow) -> None:
        _enter_demo(main_window)
        case = _make_active_case()

        main_window.set_active_case(case)

        # Case should NOT have been attached
        assert main_window.active_case is None

    def test_set_active_case_allowed_in_normal(self, main_window: MainWindow) -> None:
        case = _make_active_case()
        mock_persistor = MagicMock(return_value=True)
        main_window._case_persistor = mock_persistor

        main_window.set_active_case(case)

        assert main_window.active_case is case
        mock_persistor.assert_called_once_with(case)

    def test_switch_project_blocked_in_demo(self, main_window: MainWindow) -> None:
        """Cannot switch to a non-universal project preset while in demo mode."""
        from kokertechdfs.presets import ProjectPreset

        _enter_demo(main_window)

        test_preset = ProjectPreset(
            id="test-project",
            name="Test Project",
            description="A test project preset",
            module_ids=["core"],
        )

        result = main_window.switch_project(test_preset, case_choice="neutral")
        assert result is False
        # Status bar should show a message about demo mode
        assert "Demo Mode" in main_window._status_bar._msg_label.text()

    def test_clearing_case_allowed_in_demo(self, main_window: MainWindow) -> None:
        """Clearing case context (None) is allowed even in demo mode."""
        _enter_demo(main_window)

        # Setting None (clearing) should not be blocked
        mock_persistor = MagicMock(return_value=True)
        main_window._case_persistor = mock_persistor

        main_window.set_active_case(None)
        # None case is allowed — it clears context
        mock_persistor.assert_called_once_with(None)

    def test_switch_to_universal_not_blocked(self, main_window: MainWindow) -> None:
        """Switching to universal (no case context) is allowed in demo mode."""
        _enter_demo(main_window)

        result = main_window.switch_project(UNIVERSAL_CATALOG, case_choice="neutral")
        # Already on universal — returns False as a no-op, not blocked
        assert result is False


# -- Safety banner in ModuleWindow -------------------------------------------


class TestDemoSafetyBanner:
    """A warning banner appears in ModuleWindow when demo mode is activated."""

    def test_banner_shown_on_demo_enable(self) -> None:
        win = ModuleWindow(SAMPLE_MODULE, lambda aid, p: {"ok": True})

        win.set_demo_mode(True)

        banner = win.result_view.banner
        assert banner.text() != ""
        assert "DEMO MODE" in banner.text()
        assert "not attach" in banner.text()
        win.close()

    def test_banner_not_empty_by_default(self) -> None:
        """The banner label exists but has no demo-related content by default."""
        win = ModuleWindow(SAMPLE_MODULE, lambda aid, p: {"ok": True})

        # The banner is a QLabel — it may have default empty text or no text
        # but it should not contain demo safety keywords
        text = win.result_view.banner.text()
        assert "DEMO MODE" not in text
        win.close()

    def test_banner_contains_safety_keywords(self) -> None:
        win = ModuleWindow(SAMPLE_MODULE, lambda aid, p: {"ok": True})
        win.set_demo_mode(True)

        text = win.result_view.banner.text().lower()
        assert "demo" in text
        assert "live case" in text or "not attach" in text
        assert "separate" in text or "demo directory" in text
        win.close()
