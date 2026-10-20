"""Tests for active-case persistence through the engine-compatible config."""

from __future__ import annotations

from pathlib import Path

from dfs.core.case import create_case_workspace
from dfs.core.config import DfsConfig, LoadedConfig, _load_from_path, save_config
from kokertechdfs.case_persistence import persist_active_case, restore_active_case
from kokertechdfs.ui.case_context_dialog import ActiveCase


def test_restore_active_case_requires_a_valid_manifest(tmp_path: Path) -> None:
    case_dir = tmp_path / "CASE-001"
    create_case_workspace(
        case_dir=case_dir,
        case_id="CASE-001",
        examiner="Examiner",
        title="Recovered handset",
    )
    config_path = tmp_path / "dfs.toml"
    save_config(
        DfsConfig(
            active_case_id="CASE-001",
            active_case_dir=str(case_dir),
        ),
        config_path,
    )

    loaded = LoadedConfig(_load_from_path(config_path), config_path)

    restored = restore_active_case(loaded)

    assert restored == ActiveCase(
        case_id="CASE-001",
        label="Recovered handset",
        case_dir=case_dir,
    )


def test_restore_active_case_rejects_stale_or_mismatched_state(tmp_path: Path) -> None:
    case_dir = tmp_path / "CASE-002"
    create_case_workspace(
        case_dir=case_dir,
        case_id="CASE-002",
        examiner="Examiner",
        title="Other case",
    )
    config_path = tmp_path / "dfs.toml"
    save_config(
        DfsConfig(
            active_case_id="CASE-001",
            active_case_dir=str(case_dir),
        ),
        config_path,
    )

    loaded = LoadedConfig(_load_from_path(config_path), config_path)

    assert restore_active_case(loaded) is None
    assert (
        restore_active_case(
            LoadedConfig(
                DfsConfig(
                    active_case_id="CASE-MISSING",
                    active_case_dir=str(tmp_path / "missing"),
                ),
                config_path,
            )
        )
        is None
    )


def test_persist_active_case_round_trips_create_and_clear(tmp_path: Path) -> None:
    config_path = tmp_path / "dfs.toml"
    loaded = LoadedConfig(DfsConfig(log_level="DEBUG"), config_path)
    case_dir = tmp_path / "CASE-003"
    active = ActiveCase("CASE-003", "New case", case_dir)

    persist_active_case(loaded, active)
    saved = _load_from_path(config_path)
    assert saved.log_level == "DEBUG"
    assert saved.active_case_id == "CASE-003"
    assert saved.active_case_dir == str(case_dir.resolve())

    persist_active_case(LoadedConfig(saved, config_path), None)
    cleared = _load_from_path(config_path)
    assert cleared.active_case_id is None
    assert cleared.active_case_dir is None
