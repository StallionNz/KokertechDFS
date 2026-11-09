from __future__ import annotations

import lzma
import pathlib
from unittest.mock import MagicMock

import pytest

from dfs.core.case import create_case_workspace
from dfs.core.exceptions import DeviceError
from dfs.core.execution_policy import ExecutionIntent
from dfs.modules.runtime import booster as booster_module
from dfs.modules.runtime.booster import FridaBooster


def _intent(tmp_path: pathlib.Path) -> ExecutionIntent:
    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="CASE-FRIDA", examiner="Tester", title="Frida")
    return ExecutionIntent(
        operator="Tester",
        case_dir=case_dir,
        target="device123",
        vector="runtime.frida",
        risk="high",
        mode="lab-live",
        capability_status="implemented-live",
        confirmed=True,
    )


def _booster(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> FridaBooster:
    booster = FridaBooster(MagicMock(), "device123", execution_intent=_intent(tmp_path))
    monkeypatch.setattr(pathlib.Path, "home", MagicMock(return_value=tmp_path))
    return booster


def _dest(tmp_path: pathlib.Path) -> pathlib.Path:
    return tmp_path / ".cache" / "dfs" / "frida" / "frida-server-16.2.1-android-arm64"


def test_download_refuses_an_archive_that_expands_past_the_cap(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    booster = _booster(tmp_path, monkeypatch)
    monkeypatch.setattr(booster_module, "_MAX_SERVER_BYTES", 1024)
    monkeypatch.setattr(
        booster_module, "http_get", MagicMock(return_value=lzma.compress(b"\x00" * 4096))
    )

    with pytest.raises(DeviceError, match="expands beyond"):
        booster.download_server("16.2.1", "android-arm64", expected_sha256="a" * 64)

    assert not _dest(tmp_path).exists()


def test_download_digest_mismatch_leaves_no_cached_binary(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    booster = _booster(tmp_path, monkeypatch)
    monkeypatch.setattr(
        booster_module,
        "http_get",
        MagicMock(return_value=lzma.compress(b"y" * 1000005)),
    )

    with pytest.raises(DeviceError, match="mismatch"):
        booster.download_server("16.2.1", "android-arm64", expected_sha256="0" * 64)

    dest = _dest(tmp_path)
    assert not dest.exists()
    assert list(dest.parent.glob("*.part")) == []
