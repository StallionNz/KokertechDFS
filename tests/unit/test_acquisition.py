from __future__ import annotations

import json
from typing import Any

from dfs.core.acquisition import (
    AcquisitionLog,
    AcquisitionStatus,
    collect_acquisition_failures,
    resolve_status,
    summarize_acquisition,
)


def test_resolve_status_reports_a_failure_even_when_data_was_found() -> None:
    """A result assembled without one of its sources is not a clean result."""
    assert resolve_status(found=True) is AcquisitionStatus.OK
    assert resolve_status(found=False) is AcquisitionStatus.EMPTY
    assert resolve_status(found=True, errors=[{"source": "x"}]) is AcquisitionStatus.FAILED
    assert resolve_status(found=False, errors=[{"source": "x"}]) is AcquisitionStatus.FAILED


def test_a_recorded_failure_is_not_indistinguishable_from_absence() -> None:
    log = AcquisitionLog(subject="lockscreen_audit")
    assert log.status(found=False) is AcquisitionStatus.EMPTY

    log.record(
        source="/data/system/locksettings.db",
        operation="pull and select",
        error=RuntimeError("adb: device offline"),
    )

    assert log.status(found=False) is AcquisitionStatus.FAILED
    assert log.status(found=True) is AcquisitionStatus.FAILED
    assert log.failed is True
    assert log.summary() == "1 source unreadable"


def test_a_clean_log_reports_nothing() -> None:
    log = AcquisitionLog(subject="lockscreen_audit")
    assert log.failed is False
    assert log.summary() is None
    assert log.sources() == []
    assert log.as_dicts() == []


def test_recorded_errors_serialize_with_the_exception_type_and_message() -> None:
    log = AcquisitionLog(subject="crypto_wallet_scan")
    log.record(source="a.txt", operation="read file", error=ValueError("bad header"))
    log.record(source="b.db", operation="select", error=OSError("gone"))

    assert log.sources() == ["a.txt", "b.db"]
    assert log.summary() == "2 sources unreadable"

    payload = json.loads(json.dumps(log.as_dicts()))
    assert payload[0] == {
        "source": "a.txt",
        "operation": "read file",
        "error": "ValueError: bad header",
    }
    assert payload[1]["error"] == "OSError: gone"


def test_collect_finds_failures_nested_anywhere_in_a_payload() -> None:
    payload: dict[str, Any] = {
        "findings": [
            {"id": "clean", "details": {"status": "ok", "acquisition_errors": []}},
            {
                "id": "audit",
                "details": {
                    "status": "failed",
                    "acquisition_errors": [
                        {
                            "source": "/data/system/locksettings.db",
                            "operation": "pull and select",
                            "error": "DeviceError: timeout",
                        }
                    ],
                },
            },
            {"id": "status-only", "status": "failed"},
        ]
    }

    failures = collect_acquisition_failures(payload)

    assert len(failures) == 2
    # A failure recorded without a source is attributed to the finding that
    # reported it, so the report can still name what went wrong.
    assert {failure["source"] for failure in failures} == {
        "/data/system/locksettings.db",
        "status-only",
    }
    recorded = next(
        failure for failure in failures if failure["source"] == "/data/system/locksettings.db"
    )
    assert recorded["operation"] == "pull and select"
    assert recorded["error"] == "DeviceError: timeout"


def test_collect_ignores_a_clean_payload_and_bounds_deep_nesting() -> None:
    assert collect_acquisition_failures({"status": "ok", "acquisition_errors": []}) == []
    assert collect_acquisition_failures(None) == []
    assert collect_acquisition_failures([]) == []

    nested: dict[str, Any] = {"status": "failed"}
    for _ in range(40):
        nested = {"details": nested}
    # The walker must terminate on a payload that nests arbitrarily deep, even if
    # it stops looking before the bottom.
    assert isinstance(collect_acquisition_failures(nested), list)


def test_summarize_reports_partial_versus_complete() -> None:
    complete = summarize_acquisition({"findings": [{"status": "ok", "acquisition_errors": []}]})
    assert complete["status"] == "complete"
    assert complete["failed_count"] == 0
    assert complete["summary"] is None

    partial = summarize_acquisition(
        {
            "a": [{"status": "failed", "acquisition_errors": [{"source": "one", "error": "boom"}]}],
            "b": {"status": "failed", "acquisition_errors": [{"source": "two", "error": "bang"}]},
        }
    )
    assert partial["status"] == "partial"
    assert partial["failed_count"] == 2
    assert set(partial["sources"]) == {"one", "two"}
    assert partial["summary"] == "partial: 2 sources unreadable"
