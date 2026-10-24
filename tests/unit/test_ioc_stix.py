import json

from dfs.modules.intelligence import ioc as ioc_mod
from dfs.modules.intelligence.ioc import parse_stix_bundle_for_iocs


def test_parse_stix_bundle_for_iocs_domain_and_ip() -> None:
    bundle = {
        "type": "bundle",
        "objects": [
            {
                "type": "indicator",
                "pattern": "[domain-name:value = 'example.com'] AND [ipv4-addr:value = '1.2.3.4']",
            }
        ],
    }
    out = parse_stix_bundle_for_iocs(bundle, location="x")
    kinds = {m.kind for m in out}
    assert "domain" in kinds
    assert "ipv4" in kinds


def test_a_non_stix_body_yields_no_indicators_and_an_error(monkeypatch) -> None:
    """An HTML login page is a failed read, not a source of indicators."""
    monkeypatch.setattr(
        ioc_mod,
        "http_get",
        lambda _url, **_kwargs: b"<html><body>sign in at https://idp.example/login</body></html>",
    )

    errors: list[str] = []
    hits = ioc_mod.load_stix_indicators_from_url("https://feed.test", errors=errors)

    assert hits == []
    assert errors and "feed.test" in errors[0]
    assert "not JSON" in errors[0]


def test_load_stix_url_returns_the_bundle_indicators(monkeypatch) -> None:
    bundle = json.dumps(
        {"objects": [{"type": "indicator", "pattern": "[domain-name:value = 'example.com']"}]}
    ).encode()
    monkeypatch.setattr(ioc_mod, "http_get", lambda _url, **_kwargs: bundle)

    errors: list[str] = []
    hits = ioc_mod.load_stix_indicators_from_url("https://feed.test", errors=errors)

    assert [hit.ioc for hit in hits] == ["example.com"]
    assert errors == []
