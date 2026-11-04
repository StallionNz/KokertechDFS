"""Tests for dfs_headless_cli._tui_callback_analyze and _tui_callback_plugins."""

from __future__ import annotations

import dataclasses
import json
import pathlib
from types import SimpleNamespace
from typing import Any

import pytest

from dfs_headless_cli._tui_callback_helpers import (
    _bool_param,
    _csv_list,
    _err,
    _int_param,
    _ok,
    _opt,
    _path_param,
    _require,
    _safe_name,
)

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


@dataclasses.dataclass
class _Artifact:
    name: str = "test.artifact"
    records: list[Any] = dataclasses.field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name}


@dataclasses.dataclass
class _IOC:
    indicator: str = "192.0.2.1"
    type: str = "ip"


class _CbNamespace:
    def __init__(self) -> None:
        self.dataclasses = dataclasses
        self.json = json
        self.pathlib = pathlib
        self._ok = _ok
        self._err = _err
        self._require = _require
        self._opt = _opt
        self._path_param = _path_param
        self._csv_list = _csv_list
        self._safe_name = _safe_name
        self._bool_param = _bool_param
        self._int_param = _int_param
        self._resolve_case_output = lambda o, c, area, filename: (o, False)
        self._register_case_output = lambda *a, **kw: None
        self.log = SimpleNamespace(debug=lambda *a, **kw: None)
        self.case_output_path = lambda *a, **kw: pathlib.Path("/tmp/out.json")
        self.write_json = lambda *a, **kw: None
        self.parse_directory_as_aleapp = lambda d, **_kw: [_Artifact()]
        self.detect_iocs = lambda records: [_IOC()]
        self.plugin_inventory = lambda reload=False: {
            "api_version": "1.0",
            "loaded": [
                {
                    "metadata": {"name": "TestPlugin", "version": "1.0"},
                    "source": "test_plugin.py",
                    "commands": ["test-cmd"],
                },
            ],
            "failures": [
                {"source": "bad_plugin.py", "error": "ImportError"},
            ],
        }


def _make_cb(**overrides: Any) -> _CbNamespace:
    cb = _CbNamespace()
    for k, v in overrides.items():
        setattr(cb, k, v)
    return cb


# ---------------------------------------------------------------------------
# Analyze tests
# ---------------------------------------------------------------------------


class TestAnalyzeEvidence:
    def test_analyze_evidence_no_output(self) -> None:
        from dfs_headless_cli._tui_callback_analyze import handle

        result = handle(None, "analyze.evidence", {"input_dir": "/tmp/evidence"}, cb=_make_cb())
        assert result is not None
        assert result["ok"] is True
        data = json.loads(result["data_json"])
        assert "artifacts" in data
        assert "iocs" in data

    def test_analyze_evidence_with_output(self, tmp_path: pathlib.Path) -> None:
        from dfs_headless_cli._tui_callback_analyze import handle

        output = tmp_path / "output.json"
        result = handle(
            None,
            "analyze.evidence",
            {
                "input_dir": "/tmp/evidence",
                "output": str(output),
            },
            cb=_make_cb(),
        )
        assert result is not None
        assert result["ok"] is True
        assert str(output) in result["message"]

    def test_analyze_evidence_with_patterns(self) -> None:
        from dfs_headless_cli._tui_callback_analyze import handle

        result = handle(
            None,
            "analyze.evidence",
            {
                "input_dir": "/tmp/evidence",
                "patterns": "pattern1,pattern2",
            },
            cb=_make_cb(),
        )
        assert result is not None
        assert result["ok"] is True

    def test_analyze_evidence_unknown_action(self) -> None:
        from dfs_headless_cli._tui_callback_analyze import handle

        result = handle(None, "unknown.action", {}, cb=_make_cb())
        assert result is None


# ---------------------------------------------------------------------------
# Plugins tests
# ---------------------------------------------------------------------------


class TestPluginsList:
    def test_plugins_list_text(self) -> None:
        from dfs_headless_cli._tui_callback_plugins import handle

        result = handle(None, "plugins.list", {}, cb=_make_cb())
        assert result is not None
        assert result["ok"] is True
        data = json.loads(result["data_json"])
        assert "text" in data
        assert "TestPlugin" in data["text"]

    def test_plugins_list_json(self) -> None:
        from dfs_headless_cli._tui_callback_plugins import handle

        result = handle(None, "plugins.list", {"format": "json"}, cb=_make_cb())
        assert result is not None
        assert result["ok"] is True
        data = json.loads(result["data_json"])
        assert "loaded" in data
        assert len(data["loaded"]) == 1

    def test_plugins_list_reload(self) -> None:
        from dfs_headless_cli._tui_callback_plugins import handle

        result = handle(None, "plugins.list", {"reload": "true"}, cb=_make_cb())
        assert result is not None
        assert result["ok"] is True

    def test_plugins_list_unknown_action(self) -> None:
        from dfs_headless_cli._tui_callback_plugins import handle

        result = handle(None, "unknown.action", {}, cb=_make_cb())
        assert result is None
