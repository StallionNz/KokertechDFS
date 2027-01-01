"""Capture analysis must stay affordable on multi-GB captures.

`analyze_pcap` read the whole file into memory and decoded it, then the native
reader read it again, then scapy materialised every packet. Case enrichment then
parsed every capture twice on top of that.
"""

from __future__ import annotations

import pathlib

import pytest


def test_raw_text_scan_is_skipped_above_the_limit(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import dfs.modules.network.parser as parser_mod

    capture = tmp_path / "capture.pcap"
    capture.write_bytes(b"GET /v1/users HTTP/1.1\r\nHost: api.example.com\r\n\r\n")
    monkeypatch.setattr(parser_mod, "_RAW_TEXT_SCAN_LIMIT_BYTES", 4)

    assert parser_mod._raw_file_texts(capture) == []


def test_an_oversized_capture_is_never_read_whole(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import dfs.modules.network.parser as parser_mod

    capture = tmp_path / "capture.pcap"
    capture.write_text("GET /v1 HTTP/1.1\r\nHost: api.example.com\r\n\r\n", encoding="utf-8")
    monkeypatch.setattr(parser_mod, "_RAW_TEXT_SCAN_LIMIT_BYTES", 1)

    reads: list[pathlib.Path] = []
    real_read_bytes = pathlib.Path.read_bytes

    def recording_read_bytes(self: pathlib.Path) -> bytes:
        # Only the capture counts: importing the fallback parser on some
        # platforms reads its own data files through Path.read_bytes, and
        # that is not the oversized capture being read whole.
        if self == capture:
            reads.append(self)
        return real_read_bytes(self)

    monkeypatch.setattr(pathlib.Path, "read_bytes", recording_read_bytes)
    parser_mod.analyze_pcap(capture)

    assert reads == []


def test_a_skipped_raw_text_scan_loses_no_http_endpoints(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-5, measured against a real capture: skipping the scan loses nothing.

    On a 64.7 MiB pcap holding two HTTP requests (measured 2026-10-21) the scan
    is skipped by default and the endpoint set was still the same four rows as
    with the scan forced, because the packet texts both reach `texts` anyway.
    Forcing the scan cost 17s and a 259 MiB peak against 0.1 MB in 0.13s.
    """
    pytest.importorskip("scapy.all")
    from scapy.all import IP, TCP, Ether, PcapWriter, Raw

    import dfs.modules.network.parser as parser_mod
    from dfs.modules.network.api_discovery import extract_api_endpoints_from_pcap

    capture = tmp_path / "capture.pcap"
    with PcapWriter(str(capture)) as writer:
        for path in ("/v1/orders", "/v1/users"):
            writer.write(
                Ether()
                / IP(src="10.0.0.5", dst="10.0.0.9")
                / TCP(sport=40000, dport=80)
                / Raw(f"GET {path} HTTP/1.1\r\nHost: api.example.com\r\n\r\n".encode())
            )

    def endpoints(analysis: dict[str, object]) -> set[str]:
        discovery = extract_api_endpoints_from_pcap(capture, analysis=analysis)
        return {str(row["endpoint"]) for row in discovery["endpoints"]}

    monkeypatch.setattr(parser_mod, "_RAW_TEXT_SCAN_LIMIT_BYTES", 10**9)
    scanned = parser_mod.analyze_pcap(capture)

    monkeypatch.setattr(parser_mod, "_RAW_TEXT_SCAN_LIMIT_BYTES", 1)
    skipped = parser_mod.analyze_pcap(capture)

    assert skipped["status"] == "ok"
    assert skipped["http"]["request_count"] == 2
    assert endpoints(skipped) == endpoints(scanned)
    assert "api.example.com/v1/orders" in endpoints(skipped)


def test_a_skipped_scan_of_an_undecodable_link_type_says_so(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-5 is real where the packet readers yield no text at all.

    Measured 2026-10-21 with LINKTYPE_USER0 (147), which the native reader
    counts but does not parse and whose packet count suppresses the scapy
    fallback: 0.5 MiB found 2 endpoints from the raw text, 65.6 MiB found 0
    with status `ok`. The payload now carries `text_scan` and the discovery
    says the scan was skipped, so "no endpoints" cannot mean both things.
    """
    pytest.importorskip("scapy.all")
    from scapy.all import IP, TCP, Ether, PcapWriter, Raw

    import dfs.modules.network.parser as parser_mod
    from dfs.modules.network.api_discovery import (
        extract_api_endpoints_from_pcap,
        summarize_pcap,
    )

    capture = tmp_path / "user0.pcap"
    with PcapWriter(str(capture), linktype=147) as writer:
        writer.write(
            Ether()
            / IP(src="10.0.0.5", dst="10.0.0.9")
            / TCP(sport=40000, dport=80)
            / Raw(b"https://api.linktype.test/api/v2/orders?tenant=acme\r\n")
        )

    monkeypatch.setattr(parser_mod, "_RAW_TEXT_SCAN_LIMIT_BYTES", 10**9)
    scanned = parser_mod.analyze_pcap(capture)
    scanned_endpoints = extract_api_endpoints_from_pcap(capture, analysis=scanned)["endpoints"]
    assert scanned["text_scan"] == "scanned"
    assert [row["endpoint"] for row in scanned_endpoints]

    monkeypatch.setattr(parser_mod, "_RAW_TEXT_SCAN_LIMIT_BYTES", 1)
    skipped = parser_mod.analyze_pcap(capture)
    discovery = extract_api_endpoints_from_pcap(capture, analysis=skipped)

    assert skipped["text_scan"] == "skipped"
    assert skipped["status"] == "ok"  # the packets were counted, just not decoded
    assert discovery["text_scan"] == "skipped"
    assert discovery["endpoints"] == []
    assert summarize_pcap(capture, analysis=skipped)["text_scan"] == "skipped"
    assert any("not scanned" in note for note in discovery["review_notes"])


def test_case_enrichment_parses_a_capture_once(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import dfs.modules._case_enrichment_runs as runs_mod

    capture = tmp_path / "capture.pcap"
    capture.write_bytes(b"pcap")
    artifact = {
        "artifact_id": "artifact-0001",
        "path": "capture.pcap",
        "category": "network-capture",
    }
    parses: list[pathlib.Path] = []

    def fake_analyze(path: pathlib.Path) -> dict[str, str]:
        parses.append(path)
        return {"status": "ok"}

    monkeypatch.setattr(runs_mod, "analyze_pcap", fake_analyze)
    monkeypatch.setattr(runs_mod, "summarize_pcap", lambda _path, **_kwargs: {"summary": "s"})
    monkeypatch.setattr(runs_mod, "extract_api_endpoints_from_pcap", lambda _path, **_kwargs: [])
    monkeypatch.setattr(
        runs_mod, "network_summary_payload", lambda data, input_path: {"data": data}
    )
    monkeypatch.setattr(runs_mod, "api_discovery_payload", lambda data, input_path: {"data": data})

    runs = runs_mod._pcap_runs(artifact, capture)

    assert len(parses) == 1
    assert len(runs) == 2
