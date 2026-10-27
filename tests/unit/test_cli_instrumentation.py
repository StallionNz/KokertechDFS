"""Secret-bearing CLI options must not reach the log line or the crash report.

``DfsCommand.invoke`` records ``ctx.params`` twice: once in the ``cli_start`` log
event and once in ``extra`` of the paste-ready error report. ``--token`` and
``--password`` carry live credentials — a TAXII token, a lab WiFi password — so
both records must say that a secret was supplied rather than what it was.

The sentinel below is a fixture string, not a credential. Assertions are made
against the payload handed to the logger and against ``format_report``, because
that is what reaches the terminal, the case's ``engine.jsonl`` and the report a
user attaches to a bug file.
"""

from __future__ import annotations

import json

import click
from click.testing import CliRunner

SENTINEL = "SENTINEL-NOT-A-REAL-CREDENTIAL"


class _LogRecorder:
    """Stand-in for the structlog logger: keeps the event dicts it is handed."""

    def __init__(self) -> None:
        self.events: list[dict[str, object]] = []

    def _record(self, event: str, **fields: object) -> None:
        self.events.append({"event": event, **fields})

    info = _record
    error = _record
    warning = _record
    debug = _record

    def of(self, event: str) -> dict[str, object]:
        return next(entry for entry in self.events if entry["event"] == event)


def _failing_command() -> click.Command:
    from dfs.core import cli_instrumentation as ci

    @click.command(cls=ci.DfsCommand)
    @click.option("--token")
    @click.option("--password")
    @click.option("--pin")
    @click.option("--case-id")
    def cmd(token: str | None, password: str | None, pin: str | None, case_id: str | None) -> None:
        raise RuntimeError("network down")

    return cmd


def test_the_cli_log_redacts_secret_options(monkeypatch) -> None:
    import dfs.core.logging as dfs_logging

    recorder = _LogRecorder()
    monkeypatch.setattr(dfs_logging, "get_logger", lambda: recorder)

    result = CliRunner().invoke(
        _failing_command(),
        [
            "--token",
            SENTINEL,
            "--password",
            SENTINEL,
            "--pin",
            SENTINEL,
            "--case-id",
            "C-1",
        ],
    )

    assert result.exit_code != 0
    started = recorder.of("cli_start")
    assert started["params"] == {
        "token": "***",
        "password": "***",
        "pin": "***",
        "case_id": "C-1",
    }
    # Not just the one field: no event of the run may carry the value.
    assert SENTINEL not in json.dumps(recorder.events)


def test_the_crash_report_redacts_secret_options(monkeypatch) -> None:
    import dfs.core.logging as dfs_logging
    from dfs.core import error_report

    formatted: list[str] = []
    real_capture = error_report.capture

    def _spy(operation: str, *, device_serial=None, extra=None):
        report = real_capture(operation, device_serial=device_serial, extra=extra)
        formatted.append(error_report.format_report(report))
        return report

    monkeypatch.setattr(error_report, "capture", _spy)
    monkeypatch.setattr(dfs_logging, "get_logger", lambda: _LogRecorder())

    CliRunner().invoke(
        _failing_command(),
        ["--token", SENTINEL, "--case-id", "C-1"],
    )

    assert formatted, "the crash path produced no report"
    text = formatted[0]
    assert SENTINEL not in text
    assert "'token': '***'" in text
    assert "'case_id': 'C-1'" in text


def test_a_non_secret_option_keeps_its_value(monkeypatch) -> None:
    """Redaction must not turn the log into a wall of asterisks."""
    import dfs.core.logging as dfs_logging

    recorder = _LogRecorder()
    monkeypatch.setattr(dfs_logging, "get_logger", lambda: recorder)

    CliRunner().invoke(_failing_command(), ["--case-id", "C-1"])

    assert recorder.of("cli_start")["params"] == {
        "token": None,
        "password": None,
        "pin": None,
        "case_id": "C-1",
    }


def test_a_key_that_names_a_label_is_not_treated_as_a_credential() -> None:
    """``\\bkey\\b`` must not swallow ``label_key``/``gpg_key_id`` (the over-redaction risk)."""
    from dfs.core import cli_instrumentation as ci

    params = {
        "label_key": "HOME",
        "gpg_key_id": "ABCDEF",
        "serial": "emulator-5554",
        "api_key": "k",
        "api-key": "k",
    }

    redacted = ci._redact_params(params)

    assert redacted["label_key"] == "HOME"
    assert redacted["gpg_key_id"] == "ABCDEF"
    assert redacted["serial"] == "emulator-5554"
    assert redacted["api_key"] == "***"
    assert redacted["api-key"] == "***"
