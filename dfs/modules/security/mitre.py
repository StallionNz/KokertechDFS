from __future__ import annotations

import dataclasses
from typing import Any

__all__ = [
    "MITRE_MOBILE_MAPPINGS",
    "MitreTechnique",
    "mitre_mobile_summary",
]


@dataclasses.dataclass(frozen=True)
class MitreTechnique:
    technique_id: str
    technique_name: str
    tactic: str
    tactic_id: str
    url: str
    finding_id: str
    finding_title: str


MITRE_MOBILE_MAPPINGS: dict[str, dict[str, str]] = {
    "debuggable": {
        "technique_id": "T1407",
        "technique_name": "Download New Code at Runtime",
        "tactic": "Defense Evasion",
        "tactic_id": "TA0030",
        "url": "https://attack.mitre.org/techniques/T1407/",
    },
    "allow_backup": {
        "technique_id": "T1409",
        "technique_name": "Access Sensitive Data in Other Applications",
        "tactic": "Credential Access",
        "tactic_id": "TA0031",
        "url": "https://attack.mitre.org/techniques/T1409/",
    },
    "allow_backup_enabled": {
        "technique_id": "T1409",
        "technique_name": "Access Sensitive Data in Other Applications",
        "tactic": "Credential Access",
        "tactic_id": "TA0031",
        "url": "https://attack.mitre.org/techniques/T1409/",
    },
    "cleartext": {
        "technique_id": "T1401",
        "technique_name": "Exploit OS Vulnerability",
        "tactic": "Initial Access",
        "tactic_id": "TA0027",
        "url": "https://attack.mitre.org/techniques/T1401/",
    },
    "exported_components": {
        "technique_id": "T1437",
        "technique_name": "Application Layer Protocol",
        "tactic": "Command and Control",
        "tactic_id": "TA0037",
        "url": "https://attack.mitre.org/techniques/T1437/",
    },
    "component_permission_gap": {
        "technique_id": "T1418",
        "technique_name": "Software Discovery",
        "tactic": "Discovery",
        "tactic_id": "TA0032",
        "url": "https://attack.mitre.org/techniques/T1418/",
    },
    "hardcoded_secret": {
        "technique_id": "T1410",
        "technique_name": "Insufficient Cryptographic Implementations",
        "tactic": "Credential Access",
        "tactic_id": "TA0031",
        "url": "https://attack.mitre.org/techniques/T1410/",
    },
    "crypto_ecb_mode": {
        "technique_id": "T1410",
        "technique_name": "Insufficient Cryptographic Implementations",
        "tactic": "Credential Access",
        "tactic_id": "TA0031",
        "url": "https://attack.mitre.org/techniques/T1410/",
    },
    "crypto_static_iv": {
        "technique_id": "T1410",
        "technique_name": "Insufficient Cryptographic Implementations",
        "tactic": "Credential Access",
        "tactic_id": "TA0031",
        "url": "https://attack.mitre.org/techniques/T1410/",
    },
    "insecure_storage_world_readable": {
        "technique_id": "T1409",
        "technique_name": "Access Sensitive Data in Other Applications",
        "tactic": "Collection",
        "tactic_id": "TA0035",
        "url": "https://attack.mitre.org/techniques/T1409/",
    },
    "webview_js_bridge_exposed": {
        "technique_id": "T1407",
        "technique_name": "Download New Code at Runtime",
        "tactic": "Defense Evasion",
        "tactic_id": "TA0030",
        "url": "https://attack.mitre.org/techniques/T1407/",
    },
    "test_keys": {
        "technique_id": "T1406",
        "technique_name": "Obfuscated Files or Information",
        "tactic": "Defense Evasion",
        "tactic_id": "TA0030",
        "url": "https://attack.mitre.org/techniques/T1406/",
    },
    "legacy_target_sdk": {
        "technique_id": "T1404",
        "technique_name": "Exploit OS Vulnerability",
        "tactic": "Initial Access",
        "tactic_id": "TA0027",
        "url": "https://attack.mitre.org/techniques/T1404/",
    },
    "legacy_min_sdk": {
        "technique_id": "T1404",
        "technique_name": "Exploit OS Vulnerability",
        "tactic": "Initial Access",
        "tactic_id": "TA0027",
        "url": "https://attack.mitre.org/techniques/T1404/",
    },
}


def mitre_mobile_summary(findings: list[Any]) -> dict[str, Any]:
    techniques_by_id: dict[str, dict[str, Any]] = {}
    tactics: dict[str, list[dict[str, Any]]] = {}

    for finding in findings:
        if dataclasses.is_dataclass(finding) and not isinstance(finding, type):
            finding_dict = dataclasses.asdict(finding)
        elif isinstance(finding, dict):
            finding_dict = finding
        else:
            continue

        f_id = str(finding_dict.get("id") or "")
        f_title = str(finding_dict.get("title") or f_id)

        # Direct match or prefix match (e.g. secret_aws -> hardcoded_secret)
        mapping = MITRE_MOBILE_MAPPINGS.get(f_id)
        if not mapping and f_id.startswith("secret_"):
            mapping = MITRE_MOBILE_MAPPINGS.get("hardcoded_secret")

        if not mapping:
            continue

        tid = mapping["technique_id"]
        tname = mapping["technique_name"]
        tactic = mapping["tactic"]
        tactic_id = mapping["tactic_id"]
        url = mapping["url"]

        if tid not in techniques_by_id:
            techniques_by_id[tid] = {
                "technique_id": tid,
                "technique_name": tname,
                "tactic": tactic,
                "tactic_id": tactic_id,
                "url": url,
                "findings": [],
            }
        techniques_by_id[tid]["findings"].append({"id": f_id, "title": f_title})

        if tactic not in tactics:
            tactics[tactic] = []
        if not any(item.get("technique_id") == tid for item in tactics[tactic]):
            tactics[tactic].append(
                {
                    "technique_id": tid,
                    "technique_name": tname,
                    "url": url,
                }
            )

    return {
        "tactics": tactics,
        "techniques": sorted(techniques_by_id.values(), key=lambda x: str(x["technique_id"])),
        "technique_count": len(techniques_by_id),
        "tactic_count": len(tactics),
    }
