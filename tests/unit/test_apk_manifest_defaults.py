"""Focused coverage for the APK manifest defaults the analysis used to skip.

``android:allowBackup`` defaults to true and cleartext traffic defaults to true
below ``targetSdk 28``. The analysis emitted a finding only for an attribute the
manifest declared, so the default, vulnerable configuration — no attribute at all
— produced no finding.
"""

from __future__ import annotations

from typing import Any

from dfs.modules.apk.static_analysis import findings_from_manifest


def _parsed_manifest(target_sdk: str | None) -> dict[str, Any]:
    """A manifest that parsed, with neither security flag declared."""
    return {
        "sdk": {"min": "21", "target": target_sdk, "max": None},
        "manifest_xml": "<manifest />",
        "manifest_flags": {
            "debuggable": False,
            "allow_backup": None,
            "uses_cleartext_traffic": None,
            "network_security_config": None,
            "backup_agent": None,
        },
        "allow_backup": None,
        "uses_cleartext_traffic": None,
    }


def _by_id(info: dict[str, Any]) -> dict[str, Any]:
    return {finding.id: finding for finding in findings_from_manifest(info)}


def test_absent_flags_on_a_vulnerable_target_sdk_produce_defaulted_findings() -> None:
    findings = _by_id(_parsed_manifest("27"))

    assert "allow_backup" in findings, "allowBackup defaults to true on every targetSdk"
    assert findings["allow_backup"].details["defaulted"] is True
    assert findings["allow_backup"].details["allowBackup"] is None

    assert "cleartext" in findings, "cleartext defaults to true below targetSdk 28"
    assert findings["cleartext"].details["defaulted"] is True
    assert findings["cleartext"].details["target_sdk"] == 27


def test_cleartext_default_stops_at_target_sdk_28() -> None:
    findings = _by_id(_parsed_manifest("28"))

    assert "allow_backup" in findings
    assert "cleartext" not in findings


def test_an_unknown_target_sdk_is_not_assumed_to_be_vulnerable() -> None:
    findings = _by_id(_parsed_manifest(None))

    assert "allow_backup" in findings
    assert "cleartext" not in findings


def test_an_unparsed_manifest_makes_no_default_claim() -> None:
    """A manifest that could not be read is not a manifest with no attributes."""
    info: dict[str, Any] = {
        "sdk": {"min": None, "target": None, "max": None},
        "manifest_xml": None,
        "allow_backup": None,
        "uses_cleartext_traffic": None,
    }

    findings = _by_id(info)

    assert "allow_backup" not in findings
    assert "cleartext" not in findings


def test_declared_flags_are_reported_without_the_defaulted_marker() -> None:
    info = _parsed_manifest("27")
    info["allow_backup"] = "true"
    info["uses_cleartext_traffic"] = "true"

    findings = _by_id(info)

    assert findings["allow_backup"].details == {"allowBackup": "true"}
    assert findings["cleartext"].details == {"usesCleartextTraffic": "true"}
