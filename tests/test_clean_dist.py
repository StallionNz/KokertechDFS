"""Tests for the packaging clean-dist helper.

The helper is loaded by file path because ``packaging/`` is not a package
(the installed ``packaging`` distribution would shadow a package import) —
the same mechanism the PyInstaller spec uses.

What it removes is the *build output*: the bundle directories a spec's COLLECT
step produces under ``dist/``. It used to remove ``dist/`` itself, which deleted
any wheel or sdist a release build had put there — those are artifacts, not build
output — so these tests assert the bundle names, not the directory.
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


def test_clean_dist_removes_the_bundle_directories(tmp_path: Path) -> None:
    _make_dir(tmp_path / "dist" / "kokertechdfs")
    _make_dir(tmp_path / "dist" / "dfs")

    removed = clean_dist_mod.clean_dist(tmp_path)

    assert removed == [tmp_path / "dist" / "kokertechdfs", tmp_path / "dist" / "dfs"]
    assert not (tmp_path / "dist" / "kokertechdfs").exists()
    assert not (tmp_path / "dist" / "dfs").exists()
    # The directory stays: a wheel built before the bundle lives beside it.
    assert (tmp_path / "dist").is_dir()


def test_clean_dist_leaves_a_release_wheel_in_place(tmp_path: Path) -> None:
    _make_dir(tmp_path / "dist" / "kokertechdfs")
    wheel = tmp_path / "dist" / "dfs-1.3.0-py3-none-any.whl"
    wheel.write_text("wheel", encoding="utf-8")

    removed = clean_dist_mod.clean_dist(tmp_path)

    assert removed == [tmp_path / "dist" / "kokertechdfs"]
    assert wheel.read_text(encoding="utf-8") == "wheel"


def test_clean_dist_skips_missing_directories(tmp_path: Path) -> None:
    removed = clean_dist_mod.clean_dist(tmp_path)

    assert removed == []


def test_clean_dist_default_keeps_build(tmp_path: Path) -> None:
    _make_dir(tmp_path / "dist" / "kokertechdfs")
    _make_dir(tmp_path / "build")

    clean_dist_mod.clean_dist(tmp_path)

    assert not (tmp_path / "dist" / "kokertechdfs").exists()
    assert (tmp_path / "build" / "stale").exists()


def test_clean_dist_with_build_removes_both(tmp_path: Path) -> None:
    _make_dir(tmp_path / "dist" / "kokertechdfs")
    _make_dir(tmp_path / "build")

    removed = clean_dist_mod.clean_dist(tmp_path, include_build=True)

    assert removed == [tmp_path / "dist" / "kokertechdfs", tmp_path / "build"]
    assert not (tmp_path / "dist" / "kokertechdfs").exists()
    assert not (tmp_path / "build").exists()


def test_clean_dist_refuses_non_directory(tmp_path: Path) -> None:
    (tmp_path / "dist").write_text("not a directory", encoding="utf-8")

    with pytest.raises(NotADirectoryError):
        clean_dist_mod.clean_dist(tmp_path)


def test_cli_removes_the_bundle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _make_dir(tmp_path / "dist" / "kokertechdfs")
    monkeypatch.setattr(clean_dist_mod, "__file__", str(tmp_path / "packaging" / "clean_dist.py"))

    exit_code = clean_dist_mod.main([])

    assert exit_code == 0
    assert not (tmp_path / "dist" / "kokertechdfs").exists()
    assert (tmp_path / "dist").is_dir()
    assert "removed" in capsys.readouterr().out


def test_cli_nothing_to_clean(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(clean_dist_mod, "__file__", str(tmp_path / "packaging" / "clean_dist.py"))

    exit_code = clean_dist_mod.main([])

    assert exit_code == 0
    assert "nothing to clean" in capsys.readouterr().out
