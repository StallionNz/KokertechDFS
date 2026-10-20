"""Bulk attack-surface sweep across installed apps, ranked by finding severity.

The sweep exists because a per-app assessment answers "how exposed is this
app?" but not "which of the hundreds of installed apps should I look at
first?". It runs the standard :func:`assess_attack_surface` pipeline per
package (pulling each APK automatically) and ranks the results.

Selection is deliberately biased towards apps that no store vetted:
``UNVETTED_INSTALLERS`` covers side-loading through the package installer,
browser and Chrome downloads, Obtainium (GitHub-direct) installs, and packages
with no installer recorded at all. Store-installed apps are scanned only when
the caller asks for them.

Ranking is a documented, additive score so a reviewer can see why an app
landed where it did:

* an APK that the host OS refuses to read (antivirus blocking it) forms its
  own tier above everything else, because a confirmed malware verdict
  outweighs any component-surface finding;
* otherwise the per-app ``risk_summary.score`` (0-100) is the base, plus
  points for reachable-but-unguarded surface, live-confirmed permission gaps,
  and a debuggable build.
"""

from __future__ import annotations

import dataclasses
import datetime
import re
from collections.abc import Callable, Iterable, Sequence
from typing import Any

from dfs.core.device import DeviceManager
from dfs.core.logging import get_logger
from dfs.modules.security.attack_surface import assess_attack_surface

log = get_logger()

#: Installers that do not vet what they install.
UNVETTED_INSTALLERS = frozenset(
    {
        "com.google.android.packageinstaller",
        "com.android.chrome",
        "com.sec.android.app.sbrowser",
        "com.sec.android.app.sbrowser.beta",
        "dev.imranr.obtainium.fdroid",
        "null",
        "",
    }
)

#: Ranking score given to an app whose APK the host OS blocks from being read.
BLOCKED_TIER_SCORE = 1000

_PACKAGE_LINE_RE = re.compile(r"^package:(?P<package>\S+)(?:\s+installer=(?P<installer>\S+))?$")


@dataclasses.dataclass(frozen=True)
class RankingWeights:
    """Documented weights behind :func:`rank_score`."""

    blocked_tier: int = BLOCKED_TIER_SCORE
    unprotected_exported: int = 1
    live_permission_gap: int = 2
    debuggable: int = 10

    def as_dict(self) -> dict[str, int]:
        return {
            "blocked_tier": self.blocked_tier,
            "unprotected_exported": self.unprotected_exported,
            "live_permission_gap": self.live_permission_gap,
            "debuggable": self.debuggable,
        }


def parse_installed_packages(output: str) -> list[dict[str, str]]:
    """Parse ``pm list packages -i`` output into package/installer records."""
    records: list[dict[str, str]] = []
    for line in output.splitlines():
        match = _PACKAGE_LINE_RE.match(line.strip())
        if not match:
            continue
        records.append(
            {
                "package": match.group("package"),
                "installer": match.group("installer") or "null",
            }
        )
    return records


def list_installed_packages(
    devices: DeviceManager, serial: str, *, timeout_s: float = 60.0
) -> list[dict[str, str]]:
    """List third-party packages on the device together with their installer."""
    output = devices.shell(serial, "pm list packages -3 -i", timeout_s=timeout_s)
    return parse_installed_packages(output)


def is_unvetted(installer: str | None) -> bool:
    return (installer or "").strip().lower() in UNVETTED_INSTALLERS


def select_candidates(
    records: Sequence[dict[str, str]],
    *,
    packages: Iterable[str] | None = None,
    installers: Iterable[str] | None = None,
    include_store_installed: bool = False,
    limit: int | None = None,
) -> list[dict[str, str]]:
    """Filter installed packages down to the apps worth scanning."""
    explicit = {str(value).strip() for value in packages or () if str(value).strip()}
    installer_filter = {
        str(value).strip().lower() for value in installers or () if str(value).strip()
    }

    selected: list[dict[str, str]] = []
    seen: set[str] = set()
    for record in records:
        package = str(record.get("package") or "").strip()
        installer = str(record.get("installer") or "").strip()
        if not package or package in seen:
            continue
        if explicit:
            if package not in explicit:
                continue
        elif installer_filter:
            if installer.lower() not in installer_filter:
                continue
        elif not include_store_installed and not is_unvetted(installer):
            continue
        seen.add(package)
        selected.append({"package": package, "installer": installer or "null"})

    if limit is not None and limit >= 0:
        selected = selected[:limit]
    return selected


def rank_score(row: dict[str, Any], *, weights: RankingWeights | None = None) -> int:
    """Score one swept app; see the module docstring for the rationale."""
    active = weights or RankingWeights()
    if row.get("blocked"):
        return active.blocked_tier
    score = int(row.get("risk_score") or 0)
    score += int(row.get("unprotected_exported") or 0) * active.unprotected_exported
    score += int(row.get("live_permission_gaps") or 0) * active.live_permission_gap
    if row.get("debuggable"):
        score += active.debuggable
    return score


def rank_rows(
    rows: Sequence[dict[str, Any]], *, weights: RankingWeights | None = None
) -> list[dict[str, Any]]:
    """Return rows ordered by risk, with the ranking score attached."""
    ranked: list[dict[str, Any]] = []
    for row in rows:
        entry = dict(row)
        entry["rank_score"] = rank_score(entry, weights=weights)
        ranked.append(entry)
    ranked.sort(key=lambda item: (-int(item["rank_score"]), str(item.get("package") or "")))
    for position, entry in enumerate(ranked, 1):
        entry["rank"] = position
    return ranked


def scan_app(
    devices: DeviceManager,
    serial: str,
    package: str,
    *,
    installer: str | None = None,
) -> dict[str, Any]:
    """Assess a single installed app, tolerating a pull or parse failure."""
    row: dict[str, Any] = {
        "package": package,
        "installer": installer,
        "unvetted_installer": is_unvetted(installer),
        "pull_attempted": False,
        "pull_succeeded": False,
        "blocked": False,
        "pull_error": None,
        "assessment_error": None,
        "static_available": False,
        "findings_total": 0,
        "severities": {"high": 0, "medium": 0, "low": 0, "info": 0},
        "finding_ids": [],
        "risk_score": 0,
        "risk_level": "info",
        "exploitability": "minimal",
        "exported_total": 0,
        "unprotected_exported": 0,
        "browsable_deeplinks": 0,
        "provider_weak": 0,
        "live_components_resolved": 0,
        "live_deeplinks_resolved": 0,
        "live_provider_resolved": 0,
        "live_permission_gaps": 0,
        "debuggable": False,
        "target_sdk": None,
        "permissions_total": 0,
    }

    try:
        report = assess_attack_surface(devices, package=package, serial=serial)
    except Exception as exc:  # noqa: BLE001 — one bad app must not end the sweep
        row["assessment_error"] = f"{type(exc).__name__}: {exc}"
        log.warning("app_sweep_assessment_failed", exc_info=True, package=package)
        return row

    raw_pull = report.get("device_pull")
    pull: dict[str, Any] = raw_pull if isinstance(raw_pull, dict) else {}
    row["pull_attempted"] = bool(pull.get("attempted"))
    row["pull_succeeded"] = bool(pull.get("succeeded"))
    row["blocked"] = bool(pull.get("blocked"))
    row["pull_error"] = pull.get("error")

    raw_scope = report.get("assessment_scope")
    scope: dict[str, Any] = raw_scope if isinstance(raw_scope, dict) else {}
    row["static_available"] = bool(scope.get("static"))
    raw_manifest = report.get("manifest")
    manifest: dict[str, Any] = raw_manifest if isinstance(raw_manifest, dict) else {}
    surface = report.get("surface")
    raw_surface_summary = surface.get("summary") if isinstance(surface, dict) else None
    surface_summary: dict[str, Any] = (
        raw_surface_summary if isinstance(raw_surface_summary, dict) else {}
    )
    live_analysis = report.get("live_analysis")
    raw_live_summary = live_analysis.get("summary") if isinstance(live_analysis, dict) else None
    live_summary: dict[str, Any] = raw_live_summary if isinstance(raw_live_summary, dict) else {}
    raw_risk = report.get("risk_summary")
    risk: dict[str, Any] = raw_risk if isinstance(raw_risk, dict) else {}
    raw_findings = report.get("findings")
    findings: list[Any] = raw_findings if isinstance(raw_findings, list) else []

    severities = {"high": 0, "medium": 0, "low": 0, "info": 0}
    for finding in findings:
        if isinstance(finding, dict):
            severity = str(finding.get("severity") or "info").lower()
            severities[severity] = severities.get(severity, 0) + 1

    manifest_sdk = manifest.get("sdk")
    sdk_info: dict[str, Any] = manifest_sdk if isinstance(manifest_sdk, dict) else {}
    manifest_permissions = manifest.get("permissions")
    permissions_list: list[Any] = (
        manifest_permissions if isinstance(manifest_permissions, list) else []
    )

    row.update(
        {
            "findings_total": len(findings),
            "severities": severities,
            "finding_ids": sorted(
                {str(item.get("id")) for item in findings if isinstance(item, dict)}
            ),
            "risk_score": int(risk.get("score") or 0),
            "risk_level": str(risk.get("level") or "info"),
            "exploitability": str(risk.get("exploitability") or "minimal"),
            "exported_total": int(surface_summary.get("exported_total") or 0),
            "unprotected_exported": int(surface_summary.get("unprotected_exported_total") or 0),
            "browsable_deeplinks": int(surface_summary.get("browsable_deeplink_total") or 0),
            "provider_weak": int(surface_summary.get("provider_weak_permission_total") or 0),
            "live_components_resolved": int(live_summary.get("component_resolved_total") or 0),
            "live_deeplinks_resolved": int(live_summary.get("deeplink_resolved_total") or 0),
            "live_provider_resolved": int(live_summary.get("provider_resolved_total") or 0),
            "live_permission_gaps": int(live_summary.get("component_permission_gap_total") or 0),
            "debuggable": bool(manifest.get("debuggable")),
            "target_sdk": sdk_info.get("target"),
            "permissions_total": len(permissions_list),
        }
    )
    return row


def sweep_installed_apps(
    devices: DeviceManager,
    serial: str,
    *,
    packages: Iterable[str] | None = None,
    installers: Iterable[str] | None = None,
    include_store_installed: bool = False,
    limit: int | None = None,
    progress: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Scan the selected installed apps and return a ranked report."""
    if not serial:
        raise ValueError("A device serial is required for an app sweep")

    records = list_installed_packages(devices, serial)
    candidates = select_candidates(
        records,
        packages=packages,
        installers=installers,
        include_store_installed=include_store_installed,
        limit=limit,
    )

    rows: list[dict[str, Any]] = []
    for candidate in candidates:
        row = scan_app(devices, serial, candidate["package"], installer=candidate["installer"])
        rows.append(row)
        if progress is not None:
            progress(row)

    ranked = rank_rows(rows)
    weights = RankingWeights()
    return {
        "serial": serial,
        "generated_at_utc": datetime.datetime.now(datetime.UTC).isoformat(),
        "selection": {
            "installed_third_party_total": len(records),
            "candidate_total": len(candidates),
            "scanned_total": len(rows),
            "include_store_installed": include_store_installed,
            "explicit_packages": sorted(
                {str(value) for value in packages or () if str(value).strip()}
            ),
            "installer_filter": sorted(
                {str(value) for value in installers or () if str(value).strip()}
            ),
            "limit": limit,
        },
        "ranking": {
            "score_components": weights.as_dict(),
            "blocked_tier": BLOCKED_TIER_SCORE,
            "order": "blocked first, then rank_score descending, then package name",
        },
        "summary": summarize(ranked),
        "apps": ranked,
    }


def summarize(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    severity_totals = {"high": 0, "medium": 0, "low": 0, "info": 0}
    for row in rows:
        for severity, count in (row.get("severities") or {}).items():
            severity_totals[severity] = severity_totals.get(severity, 0) + int(count or 0)
    return {
        "apps_scanned": len(rows),
        "apps_blocked": sum(1 for row in rows if row.get("blocked")),
        "apps_static_unavailable": sum(1 for row in rows if not row.get("static_available")),
        "apps_with_high_findings": sum(
            1 for row in rows if int((row.get("severities") or {}).get("high") or 0) > 0
        ),
        "severity_totals": severity_totals,
        "highest_rank_score": max((int(row.get("rank_score") or 0) for row in rows), default=0),
    }
