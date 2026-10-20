"""Engine logs must survive a windowed build.

A frozen windowed build (``console=False``) has no stderr an operator can read,
so ``set_log_file`` anchors every structlog record to a JSONL file — the same
directory the case already reserves for job and runtime logs.
"""

from __future__ import annotations

import json
import pathlib

import pytest

from dfs.core.config import DfsConfig
from dfs.core.logging import configure_logging, get_logger, set_log_file


@pytest.fixture(autouse=True)
def _clear_log_file():
    yield
    set_log_file(None)


def test_records_are_appended_as_json_lines(tmp_path: pathlib.Path) -> None:
    log_path = tmp_path / "logs" / "engine.jsonl"
    set_log_file(log_path)
    configure_logging(DfsConfig())

    get_logger().warning("device poll failed", serial="emulator-5554", reason="unauthorized")

    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert lines, "the sink wrote nothing"
    record = json.loads(lines[-1])
    assert record["event"] == "device poll failed"
    assert record["serial"] == "emulator-5554"
    assert record["reason"] == "unauthorized"
    assert record["level"] == "warning"
    assert "timestamp" in record, "the sink should keep the Timestamper output"


def test_clearing_the_anchor_stops_writing(tmp_path: pathlib.Path) -> None:
    log_path = tmp_path / "engine.jsonl"
    set_log_file(log_path)
    configure_logging(DfsConfig())
    get_logger().info("first")
    set_log_file(None)

    get_logger().info("second")

    text = log_path.read_text(encoding="utf-8")
    assert "first" in text
    assert "second" not in text


def test_an_unwritable_path_does_not_raise(tmp_path: pathlib.Path) -> None:
    blocker = tmp_path / "not-a-directory"
    blocker.write_text("file", encoding="utf-8")
    set_log_file(blocker / "engine.jsonl")
    configure_logging(DfsConfig())

    get_logger().error("this must not raise")
