import pathlib

from dfs.modules.network.api_discovery import (
    discover_api_endpoints_from_text,
    extract_api_endpoints_from_pcap,
    summarize_pcap,
)


def test_discover_api_endpoints_from_text_urls() -> None:
    text = "GET /v1/users HTTP/1.1\r\nHost: api.example.com\r\n\r\nhttps://a.example/x"
    out = discover_api_endpoints_from_text(text, source="x")
    eps = {e.endpoint for e in out}
    assert "https://a.example/x" in eps
    assert "api.example.com/v1/users" in eps


def test_pcap_summary_includes_http_dns_tls_hints(tmp_path: pathlib.Path) -> None:
    pcap = tmp_path / "sample.pcap"
    pcap.write_text(
        "GET /v1/users/42?limit=10 HTTP/1.1\r\n"
        "Host: api.example.com\r\n\r\n"
        "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n"
        "dns query auth.example.com answer 192.0.2.4\n"
        "server_name secure.example.com\n",
        encoding="utf-8",
    )

    discovery = extract_api_endpoints_from_pcap(pcap)
    summary = summarize_pcap(pcap)

    assert "api.example.com" in discovery["hosts"]
    assert discovery["http"]["request_count"] >= 1
    assert discovery["http"]["response_count"] >= 1
    assert "auth.example.com" in discovery["dns"]["domains"]
    assert discovery["parameter_keys"] == ["limit"]
    assert discovery["summary"]["fingerprint_count"] >= 1
    assert "secure.example.com" in discovery["tls"]["server_names"]
    assert summary["summary"]["http_request_count"] >= 1
    assert summary["summary"]["http_response_count"] >= 1


def test_a_bare_request_line_does_not_claim_https() -> None:
    """A parsed request line is cleartext; fabricating https misstates the transport."""
    from dfs.modules.network._pcap_http import extract_http_requests

    requests = extract_http_requests(["GET /login HTTP/1.1\r\nHost: evil.example\r\n\r\n"])

    assert requests[0]["url"] == "evil.example/login"
    assert requests[0]["scheme_inferred"] is True
    assert requests[0]["scheme"] is None


def test_a_full_url_keeps_the_scheme_it_carries() -> None:
    from dfs.modules.network._pcap_http import extract_http_requests

    requests = extract_http_requests(["POST https://api.example/v1/login HTTP/1.1\r\n\r\n"])
    row = next(item for item in requests if item["method"] == "POST")

    assert row["url"] == "https://api.example/v1/login"
    assert row["scheme"] == "https"
    assert row["scheme_inferred"] is False


def test_the_cleartext_note_fires_from_the_inferred_scheme() -> None:
    """Every synthesised URL used to start with https://, so this note never fired."""
    from dfs.modules.network.api_discovery import _review_notes

    notes = _review_notes([], [], [{"url": "evil.example/login", "scheme_inferred": True}], {})

    assert any("Cleartext HTTP requests" in note for note in notes)


def test_an_https_only_capture_claims_no_cleartext() -> None:
    from dfs.modules.network.api_discovery import _review_notes

    notes = _review_notes([], [], [{"url": "https://api.example/v1", "scheme_inferred": False}], {})

    assert not any("Cleartext HTTP requests" in note for note in notes)
