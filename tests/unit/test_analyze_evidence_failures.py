"""``dfs analyze evidence`` must name an artifact it could not decode.

``parse_directory_as_aleapp`` has accepted a ``failed_files`` list since 1.4.1
and ``dfs forensics parse`` reports both the count and the entries. The
``analyze evidence`` command called the callee without one, so a dump holding a
truncated ``sms.json`` beside a valid ``contacts.json`` produced a clean artifact
list and exit 0 — the one outcome the product's central rule forbids, on the
surface an operator is most likely to script.
"""

from __future__ import annotations

import json
import pathlib
from types import SimpleNamespace
from typing import Any

from click.testing import CliRunner


def _dump(tmp_path: pathlib.Path) -> pathlib.Path:
    """A readable contacts export beside a truncated SMS export."""
    (tmp_path / "sms.json").write_text('[{"body":', encoding="utf-8")
    (tmp_path / "contacts.json").write_text('[{"name": "Alice"}]', encoding="utf-8")
    return tmp_path


def _capturing_console(payloads: list[dict[str, Any]]) -> SimpleNamespace:
    return SimpleNamespace(
        print_json=lambda text: payloads.append(json.loads(text)),
        print=lambda *_a, **_k: None,
    )


def test_the_command_names_a_truncated_artifact(monkeypatch, tmp_path: pathlib.Path) -> None:
    from dfs_headless_cli import analyze as analyze_cli

    payloads: list[dict[str, Any]] = []
    monkeypatch.setattr(analyze_cli, "console", _capturing_console(payloads))

    result = CliRunner().invoke(analyze_cli.analyze, ["evidence", "--dir", str(_dump(tmp_path))])

    assert result.exit_code == 0, result.output
    failed = payloads[-1]["failed_files"]
    assert [pathlib.Path(item["path"]).name for item in failed] == ["sms.json"]
    assert failed[0]["error"]
    # The notice names the file on stderr, so it is not interleaved with the
    # JSON payload a consumer reads.
    assert "1 failed file(s)" in result.stderr
    assert "sms.json" in result.stderr


def test_a_clean_directory_reports_no_failure_and_stays_quiet(
    monkeypatch, tmp_path: pathlib.Path
) -> None:
    from dfs_headless_cli import analyze as analyze_cli

    (tmp_path / "contacts.json").write_text('[{"name": "Alice"}]', encoding="utf-8")
    payloads: list[dict[str, Any]] = []
    monkeypatch.setattr(analyze_cli, "console", _capturing_console(payloads))

    result = CliRunner().invoke(analyze_cli.analyze, ["evidence", "--dir", str(tmp_path)])

    assert result.exit_code == 0, result.output
    assert payloads[-1]["failed_files"] == []
    assert "failed file(s)" not in result.stderr


def test_the_tui_action_names_a_truncated_artifact(tmp_path: pathlib.Path) -> None:
    from tests.unit.test_tui_callback import DummyApp, build_tui_callback

    result = build_tui_callback(DummyApp())("analyze.evidence", {"input_dir": str(_dump(tmp_path))})

    assert result is not None and result["ok"] is True
    payload = json.loads(result["data_json"])
    assert [pathlib.Path(item["path"]).name for item in payload["failed_files"]] == ["sms.json"]
    assert "1 failed file(s)" in result["message"]
