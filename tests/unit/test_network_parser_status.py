"""A capture that fails to parse must say so.

``analyze_pcap`` returned the same dictionary for a capture with no packets and
for a file that is not a capture at all: the native failure was logged, the
scapy fallback was logged, and the payload simply carried ``total_packets:
None`` with no status key (SCAN_REPORT_Dfs_20261020.md, F-6). A report built on
that renders an unread file as an empty capture, which is the one thing the
acquisition contract exists to prevent.
"""

from __future__ import annotations

import pathlib

import pytest

from dfs.modules.network.parser import analyze_pcap


def test_a_file_that_is_not_a_capture_reports_failed(tmp_path: pathlib.Path) -> None:
    broken = tmp_path / "not-a-capture.pcap"
    broken.write_bytes(b"not a capture")

    out = analyze_pcap(broken)

    assert "status" in out, f"no outcome in {sorted(out)}"
    assert out["status"] == "failed"
    assert out["error"], "a failed parse must carry the reason"
    # The payload keys existing callers read are still present.
    assert {"total_packets", "protocols", "connections", "hosts"} <= set(out)


def test_the_stored_summary_carries_the_failed_parse(tmp_path: pathlib.Path) -> None:
    """The report reads the stored summary, so the outcome has to travel with it."""
    from dfs.modules.network.api_discovery import (
        extract_api_endpoints_from_pcap,
        summarize_pcap,
    )
    from dfs.modules.reporting.context import build_report_context

    broken = tmp_path / "not-a-capture.pcap"
    broken.write_bytes(b"not a capture")

    summary = summarize_pcap(broken)
    discovery = extract_api_endpoints_from_pcap(broken)

    assert summary["status"] == "failed"
    assert summary["error"]
    assert summary["acquisition_errors"]
    assert discovery["status"] == "failed"

    context = build_report_context(case_id="CASE-NET", artifacts=summary)

    assert context["acquisition"]["status"] == "partial"
    assert any(
        "not-a-capture.pcap" in failure["source"] for failure in context["acquisition"]["failures"]
    )


def test_an_undecodable_capture_without_a_fallback_is_not_empty(
    tmp_path: pathlib.Path, monkeypatch
) -> None:
    """The native reader reports 0 packets, not an error, for some flavors.

    Without the optional ``network`` extra there is no scapy fallback, so the
    only evidence is that the reader produced no packets — which an empty
    capture also produces. Reporting ``empty`` there is how an unread capture
    renders as a capture with no traffic (scan F-6).
    """
    import json

    import dfs.modules.network.parser as parser

    monkeypatch.setattr(
        "dfs.dfs_core.analyze_pcap_native",
        lambda _path: json.dumps(
            {
                "total_packets": 0,
                "protocols": {},
                "ports": {},
                "dns_records": [],
                "texts": [],
                "connection_edges": [],
            }
        ),
    )

    def no_scapy(_name: str):
        raise ModuleNotFoundError("No module named 'scapy'")

    monkeypatch.setattr(parser, "import_module", no_scapy)
    capture = tmp_path / "undecodable.pcapng"
    capture.write_bytes(b"\\x0a\\x0d\\x0d\\x0a" + b"\\x00" * 40)

    out = parser.analyze_pcap(capture)

    assert out["status"] == "failed"
    assert out["error"] and "fallback" in out["error"]


def test_a_registered_analysis_of_a_failed_capture_marks_the_report_partial(
    tmp_path: pathlib.Path,
) -> None:
    """The stored payload the report actually reads, not the parser's return value.

    ``summarize_pcap`` output is what a case stores as a ``network-analysis``
    artifact, and the report renders it through ``_traffic_analysis_payload``.
    Carrying ``status`` there is not enough: the acquisition summary has to walk
    the traffic analyses too, or the report says ``complete`` while the section
    it renders says ``failed``.
    """
    import json

    from dfs.core._case_artifacts import register_case_artifact
    from dfs.core._case_common import create_case_workspace
    from dfs.modules.network.api_discovery import summarize_pcap
    from dfs.modules.reporting.context import build_report_context

    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="C-NET", examiner="ex", title="t")
    broken = tmp_path / "not-a-capture.pcap"
    broken.write_bytes(b"not a capture")
    analysis = case_dir / "derived" / "network-analysis.json"
    analysis.write_text(json.dumps(summarize_pcap(broken)), encoding="utf-8")
    register_case_artifact(
        case_dir=case_dir,
        path=analysis,
        category="network-analysis",
        source_command="network analyze",
    )

    context = build_report_context(case_id="C-NET", artifacts=[], case_dir=case_dir)

    assert [item["status"] for item in context["traffic_analyses"]] == ["failed"]
    assert context["acquisition"]["status"] == "partial"
    assert any(
        "not-a-capture.pcap" in failure["source"] for failure in context["acquisition"]["failures"]
    )
    section = next(
        item for item in context["report_sections"] if item["title"] == "Acquisition completeness"
    )
    assert section["status"] == "high"
    assert any("not-a-capture.pcap" in detail for detail in section["details"])


def test_a_well_formed_capture_reports_ok(tmp_path: pathlib.Path) -> None:
    pytest.importorskip("scapy.all")
    from scapy.all import DNS, DNSQR, IP, UDP, PcapWriter

    capture = tmp_path / "capture.pcap"
    with PcapWriter(str(capture)) as writer:
        for index in range(4):
            writer.write(
                IP(src="10.0.0.9", dst="1.1.1.1")
                / UDP(sport=40000 + index, dport=53)
                / DNS(id=index, rd=1, qd=DNSQR(qname=f"host{index}.test.lab"))
            )

    out = analyze_pcap(capture)

    assert out["status"] == "ok"
    assert out["error"] is None
    assert out["total_packets"] >= 4


def test_a_valid_capture_with_no_packets_reports_empty(tmp_path: pathlib.Path) -> None:
    """An empty file is a capture with nothing in it, not a failed read."""
    pytest.importorskip("scapy.all")
    from scapy.all import PcapWriter

    capture = tmp_path / "empty.pcap"
    with PcapWriter(str(capture)):
        pass

    out = analyze_pcap(capture)

    assert out["status"] == "empty"
    assert out["error"] is None
    assert not out["total_packets"]
