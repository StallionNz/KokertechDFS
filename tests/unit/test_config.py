import pathlib
import subprocess
import sys

import pytest

from dfs.core.config import ConfigError, DfsConfig, _load_from_path, save_config


def test_formatter_preserves_historical_audit_without_excluding_source_or_docs() -> None:
    root = pathlib.Path(__file__).resolve().parents[2]
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "ruff",
            "format",
            "--check",
            "--force-exclude",
            "--verbose",
            "conductor/audits/AUDIT_SKILL_project-xray_20261030.md",
            "dfs/core/case.py",
            "README.md",
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "2 files already formatted" in result.stdout


def test_load_toml_nested_dfs(tmp_path: pathlib.Path) -> None:
    cfg_path = tmp_path / "dfs.toml"
    cfg_path.write_text(
        """
[dfs]
log_level = "DEBUG"
log_format = "json"
adb_path = "/usr/local/bin/adb"
""".lstrip(),
        encoding="utf-8",
    )

    cfg = _load_from_path(cfg_path)
    assert isinstance(cfg, DfsConfig)
    assert cfg.log_level == "DEBUG"
    assert cfg.log_format == "json"
    assert cfg.adb_path == "/usr/local/bin/adb"


def test_active_case_config_round_trip(tmp_path: pathlib.Path) -> None:
    cfg_path = tmp_path / "dfs.toml"
    save_config(
        DfsConfig(
            log_level="DEBUG",
            active_case_id="CASE-001",
            active_case_dir=str(tmp_path / "CASE-001"),
        ),
        cfg_path,
    )

    cfg = _load_from_path(cfg_path)
    assert cfg.active_case_id == "CASE-001"
    assert cfg.active_case_dir == str(tmp_path / "CASE-001")
    assert "[dfs]" in cfg_path.read_text(encoding="utf-8")


def test_save_config_rejects_legacy_target(tmp_path: pathlib.Path) -> None:
    with pytest.raises(ConfigError, match="TOML"):
        save_config(DfsConfig(), tmp_path / "dfs.conf")


def test_load_legacy_conf(tmp_path: pathlib.Path) -> None:
    cfg_path = tmp_path / "dfs.conf"
    cfg_path.write_text(
        """
LOG_LEVEL=WARNING
ADB_PATH=/opt/android/platform-tools/adb
""".lstrip(),
        encoding="utf-8",
    )

    cfg = _load_from_path(cfg_path)
    assert cfg.log_level == "WARNING"
    assert cfg.adb_path == "/opt/android/platform-tools/adb"
