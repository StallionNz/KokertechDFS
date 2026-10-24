"""Tests for error_report capture/format and DfsError default codes."""

from __future__ import annotations

import click
import pytest
from click.testing import CliRunner

from dfs.core.error_report import ErrorReport, capture, format_report
from dfs.core.errors import DfsErrorCode
from dfs.core.exceptions import (
    ConfigError,
    CustodyConfigError,
    CustodyTamperError,
    DeviceError,
    DfsError,
    ExploitError,
    ExternalToolError,
    ExtractionError,
    ForensicsError,
    IntelligenceError,
    ReportingError,
    RuntimeInstrumentationError,
)


def test_secret_options_are_redacted_before_they_are_recorded(monkeypatch) -> None:
    """``--token`` and ``--password`` must not reach the log or the crash report."""
    from dfs.core import cli_instrumentation as ci

    @click.command(cls=ci.DfsCommand)
    @click.option("--token")
    @click.option("--password")
    @click.option("--case-id")
    def failing_command(token: str, password: str, case_id: str) -> None:
        raise RuntimeError("network down")

    recorded: dict[str, object] = {}
    original = ci._redact_params

    def spy(params: dict[str, object]) -> dict[str, object]:
        redacted = original(params)
        recorded.update(redacted)
        return redacted

    monkeypatch.setattr(ci, "_redact_params", spy)

    result = CliRunner().invoke(
        failing_command,
        ["--token", "s3cr3t-token", "--password", "pw-value", "--case-id", "C"],
    )

    assert result.exit_code != 0
    assert recorded["token"] == "***"
    assert recorded["password"] == "***"
    assert recorded["case_id"] == "C"
    assert "s3cr3t-token" not in str(recorded)
    assert "pw-value" not in str(recorded)


# ---------------------------------------------------------------------------
# DfsError subclass default error codes
# ---------------------------------------------------------------------------


class TestDfsErrorDefaultCodes:
    """Each subclass should carry the semantically correct default code."""

    def test_config_error(self):
        exc = ConfigError("bad config")
        assert exc.error_code == "DF-0001"

    def test_external_tool_error(self):
        exc = ExternalToolError("adb missing")
        assert exc.error_code == "DF-0005"

    def test_device_error(self):
        exc = DeviceError("offline")
        assert exc.error_code == "DF-1003"

    def test_extraction_error(self):
        exc = ExtractionError("sms failed")
        assert exc.error_code == "DF-2001"

    def test_forensics_error(self):
        exc = ForensicsError("snapshot failed")
        assert exc.error_code == "DF-3001"

    def test_exploit_error(self):
        exc = ExploitError("connect failed")
        assert exc.error_code == "DF-4005"

    def test_runtime_instrumentation_error(self):
        exc = RuntimeInstrumentationError("frida attach failed")
        assert exc.error_code == "DF-5001"

    def test_intelligence_error(self):
        exc = IntelligenceError("api key missing")
        assert exc.error_code == "DF-6005"

    def test_reporting_error(self):
        exc = ReportingError("render failed")
        assert exc.error_code == "DF-7003"

    def test_custody_tamper_error(self):
        exc = CustodyTamperError("hmac mismatch")
        assert exc.error_code == "DF-8001"

    def test_custody_config_error(self):
        exc = CustodyConfigError("signing key missing")
        assert exc.error_code == "DF-8002"

    def test_base_dfs_error_no_default(self):
        exc = DfsError("generic")
        assert exc.error_code is None

    def test_dfs_error_with_explicit_code(self):
        exc = DfsError("custom", error_code="DF-9999")
        assert exc.error_code == "DF-9999"


# ---------------------------------------------------------------------------
# DfsErrorCode enum values match exception defaults
# ---------------------------------------------------------------------------


class TestErrorCodeEnum:
    """DfsErrorCode enum values should be stable and match expected patterns."""

    def test_custody_codes_exist(self):
        assert DfsErrorCode.CUSTODY_TAMPER == "DF-8001"
        assert DfsErrorCode.CUSTODY_CONFIG == "DF-8002"

    def test_all_codes_are_strings(self):
        for member in DfsErrorCode:
            assert isinstance(member.value, str)
            assert member.value.startswith("DF-")

    def test_no_duplicate_values(self):
        values = [m.value for m in DfsErrorCode]
        assert len(values) == len(set(values))


# ---------------------------------------------------------------------------
# error_report.capture extracts error_code from DfsError
# ---------------------------------------------------------------------------


class TestCaptureErrorCode:
    """capture() should extract error_code from DfsError subclasses."""

    def test_dfs_error_captures_code(self):
        try:
            raise ConfigError("bad toml")
        except ConfigError:
            report = capture("load_config")

        assert report.error_code == "DF-0001"
        assert report.exc_type == "ConfigError"
        assert "bad toml" in report.exc_message

    def test_device_error_captures_code(self):
        try:
            raise DeviceError("device offline")
        except DeviceError:
            report = capture("adb_connect")

        assert report.error_code == "DF-1003"
        assert report.exc_type == "DeviceError"

    def test_plain_exception_no_code(self):
        try:
            raise ValueError("something else")
        except ValueError:
            report = capture("do_thing")

        assert report.error_code is None
        assert report.exc_type == "ValueError"

    def test_dfs_error_without_code(self):
        try:
            raise DfsError("bare")
        except DfsError:
            report = capture("bare_call")

        assert report.error_code is None

    def test_dfs_error_with_explicit_code(self):
        try:
            raise DfsError("custom", error_code="DF-4242")
        except DfsError:
            report = capture("custom_call")

        assert report.error_code == "DF-4242"


# ---------------------------------------------------------------------------
# format_report includes error_code in output
# ---------------------------------------------------------------------------


class TestFormatReportErrorCode:
    """format_report() should include the error code line in text output."""

    def _make_report(self, error_code: str | None = None) -> ErrorReport:
        return ErrorReport(
            operation="test_op",
            timestamp="2025-01-01T00:00:00",
            exc_type="ConfigError",
            exc_message="bad config",
            error_code=error_code,
            traceback="Traceback ...\n",
            device_serial=None,
            platform_info={"python": "3.12", "platform": "test", "arch": "x86_64"},
            extra={},
        )

    def test_report_with_code(self):
        report = self._make_report(error_code="DF-0001")
        text = format_report(report)
        assert "Error Code: DF-0001" in text

    def test_report_without_code(self):
        report = self._make_report(error_code=None)
        text = format_report(report)
        assert "Error Code: N/A" in text

    def test_code_appears_after_timestamp(self):
        report = self._make_report(error_code="DF-1003")
        text = format_report(report)
        lines = text.split("\n")
        ts_idx = next(i for i, line in enumerate(lines) if "Timestamp" in line)
        ec_idx = next(i for i, line in enumerate(lines) if "Error Code" in line)
        assert ec_idx == ts_idx + 1, "Error Code should follow Timestamp"

    def test_full_end_to_end(self):
        """Exception → capture → format should include the error code."""
        try:
            raise ExternalToolError("adb not found")
        except ExternalToolError:
            report = capture("adb_version")

        text = format_report(report)
        assert "Error Code: DF-0005" in text
        assert "ExternalToolError" in text
        assert "adb not found" in text

    def test_report_preserves_extra_fields(self):
        report = self._make_report(error_code="DF-2001")
        report.extra = {"params": {"target": "sms"}}
        text = format_report(report)
        assert "DF-2001" in text
        assert "sms" in text
