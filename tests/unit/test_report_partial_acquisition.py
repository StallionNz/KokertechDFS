"""A partly-read case must not export as a clean result (scan finding F-4)."""

from __future__ import annotations

from typing import Any

from dfs.modules.reporting.context import build_report_context


def _payload(status: str, errors: list[dict[str, str]]) -> dict[str, Any]:
    return {
        "findings": [
            {"id": "lockscreen", "details": {"status": status, "acquisition_errors": errors}}
        ]
    }


def test_a_failed_source_renders_as_a_partial_acquisition() -> None:
    context = build_report_context(
        case_id="CASE-1",
        artifacts=_payload(
            "failed",
            [
                {
                    "source": "/data/system/locksettings.db",
                    "operation": "pull and select locksettings",
                    "error": "DeviceError: timeout",
                }
            ],
        ),
    )

    assert context["acquisition"]["status"] == "partial"
    assert context["acquisition"]["summary"] == "partial: 1 source unreadable"
    assert any("Acquisition is incomplete" in item for item in context["highlights"])

    section = next(
        item for item in context["report_sections"] if item["title"] == "Acquisition completeness"
    )
    assert section["status"] == "high"
    assert any("/data/system/locksettings.db" in detail for detail in section["details"])
    assert any("Partial acquisition" in note for note in context["report_preview"]["notes"])


def test_a_fully_read_payload_renders_as_complete() -> None:
    context = build_report_context(case_id="CASE-2", artifacts=_payload("ok", []))

    assert context["acquisition"]["status"] == "complete"
    assert context["acquisition"]["summary"] is None

    section = next(
        item for item in context["report_sections"] if item["title"] == "Acquisition completeness"
    )
    assert section["summary"] == "All examined sources were read."
    assert section["status"] == "low"
    assert not any("Acquisition is incomplete" in item for item in context["highlights"])
    assert not any("Partial acquisition" in note for note in context["report_preview"]["notes"])


def test_a_case_over_the_display_cap_states_the_real_failure_count() -> None:
    """80 unreadable sources must not render as the 50-item display cap."""
    errors = [
        {"source": f"source-{index:02d}", "operation": "read", "error": "boom"}
        for index in range(80)
    ]
    context = build_report_context(case_id="CASE-3", artifacts=_payload("failed", errors))

    assert context["acquisition"]["failed_total"] == 80
    assert context["acquisition"]["failures_truncated"] is True
    assert context["acquisition"]["summary"] == (
        "partial: 80 sources unreadable (showing 50 of 80)"
    )

    section = next(
        item for item in context["report_sections"] if item["title"] == "Acquisition completeness"
    )
    assert section["summary"] == "partial: 80 sources unreadable (showing 50 of 80)"
    assert section["details"][-1] == "... and 70 more not listed"
    assert any("80 source(s) unreadable" in note for note in context["report_preview"]["notes"])
