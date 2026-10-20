import dataclasses

from dfs.modules.security.mitre import MITRE_MOBILE_MAPPINGS, mitre_mobile_summary


@dataclasses.dataclass
class _FindingStub:
    id: str
    title: str


def test_mitre_mobile_summary_empty() -> None:
    res = mitre_mobile_summary([])
    assert res["technique_count"] == 0
    assert res["tactic_count"] == 0
    assert res["techniques"] == []
    assert res["tactics"] == {}


def test_mitre_mobile_summary_mappings() -> None:
    findings = [
        {"id": "debuggable", "title": "App is debuggable"},
        {"id": "allow_backup", "title": "AllowBackup enabled"},
        {"id": "cleartext", "title": "Uses cleartext traffic"},
        {"id": "secret_stripe", "title": "Hardcoded Stripe Live API Key"},
        _FindingStub(id="insecure_storage_world_readable", title="World-readable files"),
        {"id": "unknown_finding", "title": "Unknown Finding"},
    ]

    res = mitre_mobile_summary(findings)
    assert res["technique_count"] >= 4
    assert res["tactic_count"] >= 3

    # Check Defense Evasion, Credential Access, Initial Access, Collection
    tactics = res["tactics"]
    assert "Defense Evasion" in tactics
    assert "Credential Access" in tactics
    assert "Initial Access" in tactics
    assert "Collection" in tactics

    tech_ids = {t["technique_id"] for t in res["techniques"]}
    assert "T1407" in tech_ids  # debuggable
    assert "T1409" in tech_ids  # allow_backup & insecure_storage
    assert "T1401" in tech_ids  # cleartext
    assert "T1410" in tech_ids  # secret_stripe


def test_mitre_mobile_mappings_dictionary() -> None:
    assert len(MITRE_MOBILE_MAPPINGS) > 10
    for _key, mapping in MITRE_MOBILE_MAPPINGS.items():
        assert "technique_id" in mapping
        assert "technique_name" in mapping
        assert "tactic" in mapping
        assert mapping["technique_id"].startswith("T")
        assert mapping["url"].startswith("https://attack.mitre.org/")
