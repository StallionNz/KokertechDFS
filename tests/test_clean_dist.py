"""Tests for the packaging clean-dist helper.

The helper is loaded by file path because ``packaging/`` is not a package
(the installed ``packaging`` distribution would shadow a package import) —
the same mechanism the PyInstaller spec uses.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

_KOKERTECHDFS = Path(__file__).resolve().parent.parent
if str(_KOKERTECHDFS.parent) not in sys.path:
    sys.path.insert(0, str(_KOKERTECHDFS.parent))

_SPEC = importlib.util.spec_from_file_location(
    "kokertechdfs_clean_dist", _KOKERTECHDFS / "packaging" / "clean_dist.py"
)
assert _SPEC is not None and _SPEC.loader is not None
clean_dist_mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(clean_dist_mod)


def _make_dir(path: Path, marker: str = "stale") -> None:
    path.mkdir(parents=True)
    (path / marker).write_text(marker, encoding="utf-8")


def test_clean_dist_removes_existing_dist(tmp_path: Path) -> None:
    _make_dir(tmp_path / "dist")

    removed = clean_dist_mod.clean_dist(tmp_path)

    assert removed == [tmp_path / "dist"]
    assert not (tmp_path / "dist").exists()


def test_clean_dist_skips_missing_directories(tmp_path: Path) -> None:
    removed = clean_dist_mod.clean_dist(tmp_path)

    assert removed == []


def test_clean_dist_default_keeps_build(tmp_path: Path) -> None:
    _make_dir(tmp_path / "dist")
    _make_dir(tmp_path / "build")

    clean_dist_mod.clean_dist(tmp_path)

    assert not (tmp_path / "dist").exists()
    assert (tmp_path / "build" / "stale").exists()


def test_clean_dist_with_build_removes_both(tmp_path: Path) -> None:
    _make_dir(tmp_path / "dist")
    _make_dir(tmp_path / "build")

    removed = clean_dist_mod.clean_dist(tmp_path, include_build=True)

    assert removed == [tmp_path / "dist", tmp_path / "build"]
    assert not (tmp_path / "dist").exists()
    assert not (tmp_path / "build").exists()


def test_clean_dist_refuses_non_directory(tmp_path: Path) -> None:
    (tmp_path / "dist").write_text("not a directory", encoding="utf-8")

    with pytest.raises(NotADirectoryError):
        clean_dist_mod.clean_dist(tmp_path)


def test_cli_removes_dist(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _make_dir(tmp_path / "dist")
    monkeypatch.setattr(clean_dist_mod, "__file__", str(tmp_path / "packaging" / "clean_dist.py"))

    exit_code = clean_dist_mod.main([])

    assert exit_code == 0
    assert not (tmp_path / "dist").exists()
    assert "removed" in capsys.readouterr().out


def test_cli_nothing_to_clean(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(clean_dist_mod, "__file__", str(tmp_path / "packaging" / "clean_dist.py"))

    exit_code = clean_dist_mod.main([])

    assert exit_code == 0
    assert "nothing to clean" in capsys.readouterr().out
