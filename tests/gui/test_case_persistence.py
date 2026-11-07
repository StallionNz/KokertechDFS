"""GUI tests for active-case restoration and transition persistence."""

from __future__ import annotations

from pathlib import Path

import pytest

from kokertechdfs.presets import get_preset
from kokertechdfs.ui.case_context_dialog import ActiveCase, CaseContextChoice
from kokertechdfs.ui.main_window import MainWindow

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qapp):
    instance = MainWindow(catalog={"modules": []})
    yield instance
    instance.close()


def test_restore_active_case_does_not_call_persistor(qapp):
    calls = []
    window = MainWindow(
        catalog={"modules": []},
        case_persistor=lambda value: calls.append(value),
    )
    try:
        active = ActiveCase("CASE-RESTORED", "Restored", Path("case"))
        window.restore_active_case(active)

        assert window.active_case == active
        assert calls == []
        assert "CASE-RESTORED" in window.get_status_bar()._case_label.text()
    finally:
        window.close()


def test_user_case_transition_persists_new_reference(qapp):
    calls = []
    active = ActiveCase("CASE-NEW", "Created", Path("case"))
    window = MainWindow(
        catalog={"modules": []},
        case_creator=lambda: active,
        case_persistor=lambda value: calls.append(value),
    )
    try:
        assert (
            window.switch_project(
                get_preset("apk-analysis"),
                case_choice=CaseContextChoice.CREATE,
            )
            is True
        )

        assert calls == [active]
        assert window.active_case == active
    finally:
        window.close()


def test_neutral_transition_persists_case_clear(qapp):
    calls = []
    window = MainWindow(
        catalog={"modules": []},
        active_case=ActiveCase("CASE-OLD", "Existing", Path("case")),
        case_persistor=lambda value: calls.append(value),
    )
    try:
        assert (
            window.switch_project(
                get_preset("apk-analysis"),
                case_choice=CaseContextChoice.NEUTRAL,
            )
            is True
        )

        assert calls == [None]
        assert window.active_case is None
    finally:
        window.close()


def test_a_neutral_switch_clears_the_case_the_shell_shows(qapp):
    """The shell must present the case the switch left active, not the old one.

    ``switch_project`` used to assign ``self._active_case`` directly, skipping
    the one apply path that updates the status bar, the record verdict, View
    Manifest and the action context, so a neutral switch left every one of
    those naming the case the operator had just detached (scan F-18).
    """
    window = MainWindow(catalog={"modules": []})
    try:
        # The state a running window is in before the operator switches project.
        window.restore_active_case(ActiveCase("CASE-OLD", "Existing", Path("case")))
        assert "CASE-OLD" in window.get_status_bar()._case_label.text()
        assert window._view_manifest_action.isEnabled()

        assert (
            window.switch_project(
                get_preset("apk-analysis"),
                case_choice=CaseContextChoice.NEUTRAL,
            )
            is True
        )

        assert window.active_case is None
        assert window.get_status_bar()._case_label.text() == "no case"
        assert not window._view_manifest_action.isEnabled()
        assert window._context.case_id is None
    finally:
        window.close()


def test_a_create_switch_shows_the_created_case_everywhere(qapp):
    active = ActiveCase("CASE-NEW", "Created", Path("case"))
    window = MainWindow(catalog={"modules": []}, case_creator=lambda: active)
    try:
        assert (
            window.switch_project(
                get_preset("apk-analysis"),
                case_choice=CaseContextChoice.CREATE,
            )
            is True
        )

        assert "CASE-NEW" in window.get_status_bar()._case_label.text()
        assert window._view_manifest_action.isEnabled()
        assert window._context.case_id == "CASE-NEW"
    finally:
        window.close()


def test_activating_a_case_anchors_the_engine_log(tmp_path, qapp):
    """The windowed GUI has no console; the case must still get engine records."""
    from types import SimpleNamespace

    from dfs.core._case_common import create_case_workspace
    from dfs.core.config import DfsConfig
    from dfs.core.logging import get_logger, set_log_file
    from kokertechdfs.case_persistence import persist_active_case

    case_dir = create_case_workspace(
        case_dir=tmp_path / "case",
        case_id="CASE-LOG-1",
        examiner="examiner@example.com",
        title="Log anchor",
    )
    loaded = SimpleNamespace(config=DfsConfig(), path=tmp_path / "dfs.toml")

    persist_active_case(loaded, ActiveCase("CASE-LOG-1", "Log anchor", case_dir))
    try:
        get_logger().warning("engine record for the active case")
    finally:
        set_log_file(None)

    log_path = case_dir / "logs" / "engine.jsonl"
    assert log_path.is_file(), "activating a case must anchor the engine log"
    assert "engine record for the active case" in log_path.read_text(encoding="utf-8")
