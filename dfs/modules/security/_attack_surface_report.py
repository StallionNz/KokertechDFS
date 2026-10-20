from __future__ import annotations

import pathlib
from typing import Any

from dfs.core.device import DeviceManager
from dfs.core.logging import get_logger
from dfs.modules.apk.device_pull import ApkReadBlockedError, pull_apk_from_device
from dfs.modules.security._attack_surface_live import probe_findings, probe_surface
from dfs.modules.security._attack_surface_score import risk_summary
from dfs.modules.security._attack_surface_static import (
    load_static_source,
    static_findings,
    surface_inventory,
)
from dfs.modules.security.owasp import mastg_summary

log = get_logger()


def assess_attack_surface_report(
    devices: DeviceManager | None,
    *,
    package: str | None = None,
    serial: str | None = None,
    apk_path: pathlib.Path | None = None,
    artifacts_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Assess an app's attack surface, pulling the APK when only a package is given.

    A live-only run (``package`` + ``serial`` without ``apk_path`` or
    ``artifacts_path``) pulls the installed APK from the device so static
    manifest findings are available and the live probes have components to
    resolve, instead of reporting an empty surface.
    """
    if not any((package, apk_path, artifacts_path)):
        raise ValueError("Provide at least one of package, apk_path, or artifacts_path")

    pulled_path, device_pull = _pull_device_apk(
        devices,
        package=package,
        serial=serial,
        apk_path=apk_path,
        artifacts_path=artifacts_path,
    )
    try:
        report = _build_report(
            devices,
            package=package,
            serial=serial,
            apk_path=apk_path or pulled_path,
            artifacts_path=artifacts_path,
        )
    finally:
        if pulled_path is not None:
            pulled_path.unlink(missing_ok=True)

    report["device_pull"] = device_pull
    report["inputs"]["apk_path"] = str(apk_path) if apk_path is not None else None
    report["inputs"]["pulled_from_device"] = bool(device_pull["succeeded"])
    scope = report.get("assessment_scope")
    if isinstance(scope, dict) and device_pull["succeeded"]:
        scope["source_kind"] = "device-pull"
    if device_pull["attempted"] and not device_pull["succeeded"]:
        report["review_guide"]["next_steps"] = [
            f"Static manifest analysis unavailable: {device_pull['error']}. "
            "Pass --apk with a local copy to analyze the surface offline.",
            *(report["review_guide"].get("next_steps") or []),
        ]
    return report


def _pull_device_apk(
    devices: DeviceManager | None,
    *,
    package: str | None,
    serial: str | None,
    apk_path: pathlib.Path | None,
    artifacts_path: pathlib.Path | None,
) -> tuple[pathlib.Path | None, dict[str, Any]]:
    """Pull the installed APK when the caller supplied only a package."""
    pull: dict[str, Any] = {
        "attempted": False,
        "succeeded": False,
        "blocked": False,
        "package": package,
        "serial": serial,
        "apk_path": None,
        "retained": False,
        "error": None,
    }
    if apk_path is not None or artifacts_path is not None:
        return None, pull
    if devices is None or not package or not serial:
        return None, pull

    pull["attempted"] = True
    try:
        pulled = pull_apk_from_device(devices, serial, package)
    except Exception as exc:
        pull["error"] = str(exc)
        pull["blocked"] = isinstance(exc, ApkReadBlockedError)
        log.warning(
            "attack_surface_apk_pull_failed", package=package, serial=serial, error=str(exc)
        )
        return None, pull
    pull["succeeded"] = True
    pull["apk_path"] = str(pulled)
    return pulled, pull


def _build_report(
    devices: DeviceManager | None,
    *,
    package: str | None = None,
    serial: str | None = None,
    apk_path: pathlib.Path | None = None,
    artifacts_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    static_source = load_static_source(apk_path=apk_path, artifacts_path=artifacts_path)
    manifest = static_source["manifest"]
    package_name = package or static_source.get("package")
    if serial and not package_name:
        raise ValueError("Package name is required for live device probes")

    static_analysis = surface_inventory(manifest, package_name)
    findings = static_findings(manifest)
    live_analysis = probe_surface(
        devices,
        serial=serial,
        package=package_name,
        deeplinks=static_analysis["browsable_deeplinks"],
        providers=static_analysis["weak_providers"],
        exported_components=static_analysis["exported_components"],
    )
    findings.extend(probe_findings(live_analysis))
    risk = risk_summary(findings, static_analysis=static_analysis, live_analysis=live_analysis)
    mastg = mastg_summary({"findings": findings, "risk_summary": risk})

    return {
        "package": package_name,
        "manifest": manifest,
        "surface": static_analysis,
        "static_analysis": static_analysis,
        "probe_results": live_analysis,
        "live_analysis": live_analysis,
        "findings": findings,
        "risk_summary": risk,
        "mastg": mastg,
        "review_guide": {
            "static": static_analysis.get("review_queue") or [],
            "live": live_analysis.get("review_queue") or [],
            "next_steps": risk.get("next_steps") or [],
        },
        "assessment_scope": {
            "source_kind": static_source["source_kind"],
            "static": manifest is not None,
            "live": live_analysis["attempted"],
        },
        "inputs": {
            "package": package_name,
            "serial": serial,
            "apk_path": str(apk_path) if apk_path is not None else None,
            "artifacts_path": str(artifacts_path) if artifacts_path is not None else None,
        },
    }
