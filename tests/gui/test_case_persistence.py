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
