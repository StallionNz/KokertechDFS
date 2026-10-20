from __future__ import annotations

import json
import pathlib
from types import SimpleNamespace

import pytest
from click.testing import CliRunner

from dfs.modules.security import app_sweep as sweep_mod

PM_LIST_OUTPUT = """package:com.example.storeapp installer=com.android.vending
package:com.example.sideloaded installer=com.google.android.packageinstaller
package:com.example.obtainium installer=dev.imranr.obtainium.fdroid
package:com.example.unknown installer=null
package:com.example.bare
"""


def _report(
    *,
    blocked: bool = False,
    high: int = 1,
    risk_score: int = 40,
    unprotected: int = 3,
    live_gaps: int = 1,
    debuggable: bool = False,
    static: bool = True,
) -> dict:
    findings = [
        {"id": f"finding_{index}", "severity": "high" if index < high else "medium"}
        for index in range(high + 1)
    ]
    return {
        "device_pull": {
            "attempted": True,
            "succeeded": not blocked,
            "blocked": blocked,
            "error": "not readable" if blocked else None,
        },
        "assessment_scope": {"static": static, "live": True},
        "manifest": {
            "debuggable": debuggable,
            "permissions": ["android.permission.INTERNET"],
            "sdk": {"target": "36"},
        },
        "surface": {
            "summary": {
                "exported_total": 9,
                "unprotected_exported_total": unprotected,
                "browsable_deeplink_total": 2,
                "provider_weak_permission_total": 1,
            }
        },
        "live_analysis": {
            "summary": {
                "component_resolved_total": 4,
                "deeplink_resolved_total": 2,
                "provider_resolved_total": 0,
                "component_permission_gap_total": live_gaps,
            }
        },
        "risk_summary": {"score": risk_score, "level": "medium", "exploitability": "high"},
        "findings": findings,
    }


def test_parse_installed_packages_reads_installers() -> None:
    records = sweep_mod.parse_installed_packages(PM_LIST_OUTPUT)

    assert {row["package"]: row["installer"] for row in records} == {
        "com.example.storeapp": "com.android.vending",
        "com.example.sideloaded": "com.google.android.packageinstaller",
        "com.example.obtainium": "dev.imranr.obtainium.fdroid",
        "com.example.unknown": "null",
        "com.example.bare": "null",
    }


def test_select_candidates_defaults_to_unvetted_installers() -> None:
    records = sweep_mod.parse_installed_packages(PM_LIST_OUTPUT)

    selected = [row["package"] for row in sweep_mod.select_candidates(records)]

    assert "com.example.storeapp" not in selected
    assert selected == [
        "com.example.sideloaded",
        "com.example.obtainium",
        "com.example.unknown",
        "com.example.bare",
    ]


def test_select_candidates_can_include_store_installed() -> None:
    records = sweep_mod.parse_installed_packages(PM_LIST_OUTPUT)

    selected = sweep_mod.select_candidates(records, include_store_installed=True)

    assert len(selected) == 5


def test_select_candidates_honours_explicit_packages_and_installers() -> None:
    records = sweep_mod.parse_installed_packages(PM_LIST_OUTPUT)

    explicit = sweep_mod.select_candidates(records, packages=["com.example.storeapp"])
    assert [row["package"] for row in explicit] == ["com.example.storeapp"]

    by_installer = sweep_mod.select_candidates(records, installers=["com.android.vending"])
    assert [row["package"] for row in by_installer] == ["com.example.storeapp"]


def test_select_candidates_dedupes_and_limits() -> None:
    records = [
        {"package": "com.example.a", "installer": "null"},
        {"package": "com.example.a", "installer": "null"},
        {"package": "com.example.b", "installer": "null"},
    ]

    selected = sweep_mod.select_candidates(records, limit=1)

    assert len(selected) == 1
    assert selected[0]["package"] == "com.example.a"


def test_rank_rows_puts_blocked_apps_first() -> None:
    rows = [
        {"package": "com.example.noisy", "risk_score": 100, "unprotected_exported": 50},
        {"package": "com.example.blocked", "blocked": True},
    ]

    ranked = sweep_mod.rank_rows(rows)

    assert ranked[0]["package"] == "com.example.blocked"
    assert ranked[0]["rank_score"] == sweep_mod.BLOCKED_TIER_SCORE
    assert [row["rank"] for row in ranked] == [1, 2]


def test_rank_score_accumulates_documented_factors() -> None:
    base = {"package": "com.example.app", "risk_score": 20}

    assert sweep_mod.rank_score(base) == 20

    boosted = {
        "package": "com.example.app",
        "risk_score": 20,
        "unprotected_exported": 5,
        "live_permission_gaps": 2,
        "debuggable": True,
    }
    assert sweep_mod.rank_score(boosted) == 20 + 5 + 4 + 10


def test_rank_rows_breaks_ties_by_package() -> None:
    rows = [
        {"package": "com.example.b", "risk_score": 10},
        {"package": "com.example.a", "risk_score": 10},
    ]

    ranked = sweep_mod.rank_rows(rows)

    assert [row["package"] for row in ranked] == ["com.example.a", "com.example.b"]


def test_scan_app_extracts_assessment_metrics(monkeypatch) -> None:
    monkeypatch.setattr(sweep_mod, "assess_attack_surface", lambda *a, **k: _report())

    row = sweep_mod.scan_app(object(), "SERIAL", "com.example.app", installer="null")

    assert row["pull_succeeded"] is True
    assert row["blocked"] is False
    assert row["static_available"] is True
    assert row["risk_score"] == 40
    assert row["findings_total"] == 2
    assert row["severities"]["high"] == 1
    assert row["exported_total"] == 9
    assert row["unprotected_exported"] == 3
    assert row["live_permission_gaps"] == 1
    assert row["target_sdk"] == "36"
    assert row["permissions_total"] == 1


def test_scan_app_records_blocked_copy(monkeypatch) -> None:
    monkeypatch.setattr(
        sweep_mod, "assess_attack_surface", lambda *a, **k: _report(blocked=True, static=False)
    )

    row = sweep_mod.scan_app(object(), "SERIAL", "com.example.app")

    assert row["blocked"] is True
    assert row["pull_succeeded"] is False
    assert row["static_available"] is False


def test_scan_app_survives_assessment_failure(monkeypatch) -> None:
    def _boom(*_args, **_kwargs):
        raise RuntimeError("androguard exploded")

    monkeypatch.setattr(sweep_mod, "assess_attack_surface", _boom)

    row = sweep_mod.scan_app(object(), "SERIAL", "com.example.app")

    assert row["assessment_error"] == "RuntimeError: androguard exploded"
    assert row["blocked"] is False


def test_sweep_installed_apps_ranks_and_reports(monkeypatch) -> None:
    monkeypatch.setattr(
        sweep_mod,
        "list_installed_packages",
        lambda *_a, **_k: sweep_mod.parse_installed_packages(PM_LIST_OUTPUT),
    )

    def _scan(_devices, _serial, package, *, installer=None):
        if package == "com.example.unknown":
            return {"package": package, "installer": installer, "blocked": True, "severities": {}}
        return {
            "package": package,
            "installer": installer,
            "risk_score": 30 if package == "com.example.obtainium" else 10,
            "severities": {"high": 1, "medium": 0, "low": 0, "info": 0},
            "static_available": True,
        }

    monkeypatch.setattr(sweep_mod, "scan_app", _scan)
    seen: list[str] = []

    report = sweep_mod.sweep_installed_apps(
        object(), "SERIAL", limit=3, progress=lambda row: seen.append(str(row["package"]))
    )

    assert report["selection"]["candidate_total"] == 3
    assert report["selection"]["scanned_total"] == 3
    assert seen == [
        "com.example.sideloaded",
        "com.example.obtainium",
        "com.example.unknown",
    ]
    assert report["apps"][0]["package"] == "com.example.unknown"
    assert report["apps"][0]["blocked"] is True
    assert report["apps"][1]["package"] == "com.example.obtainium"
    assert report["summary"]["apps_blocked"] == 1
    assert report["summary"]["apps_with_high_findings"] == 2
    assert report["ranking"]["blocked_tier"] == sweep_mod.BLOCKED_TIER_SCORE


def test_sweep_requires_serial() -> None:
    with pytest.raises(ValueError, match="serial is required"):
        sweep_mod.sweep_installed_apps(object(), "")


def test_cli_app_sweep_writes_report(monkeypatch, tmp_path: pathlib.Path) -> None:
    from dfs_headless_cli import security as sec_cli

    lines: list[str] = []
    monkeypatch.setattr(
        sec_cli,
        "console",
        SimpleNamespace(
            print=lambda *a, **k: lines.append(" ".join(str(item) for item in a)),
            print_json=lambda *a, **k: None,
        ),
    )
    monkeypatch.setattr(
        sec_cli,
        "list_installed_packages",
        lambda *_a, **_k: sweep_mod.parse_installed_packages(PM_LIST_OUTPUT),
    )
    monkeypatch.setattr(
        sec_cli,
        "select_candidates",
        lambda records, **_k: [{"package": "com.example.sideloaded", "installer": "null"}],
    )

    def _sweep(_devices, _serial, **_kwargs):
        return {
            "serial": "S",
            "selection": {"scanned_total": 1},
            "summary": {
                "apps_scanned": 1,
                "apps_blocked": 0,
                "severity_totals": {"high": 2, "medium": 1, "low": 0},
            },
            "apps": [
                {
                    "rank": 1,
                    "rank_score": 55,
                    "package": "com.example.sideloaded",
                    "severities": {"high": 2, "medium": 1, "low": 0},
                    "exported_total": 9,
                    "unprotected_exported": 4,
                    "static_available": True,
                }
            ],
        }

    monkeypatch.setattr(sec_cli, "sweep_installed_apps", _sweep)

    out = tmp_path / "sweep.json"
    result = CliRunner().invoke(
        sec_cli.security,
        ["app-sweep", "-s", "S", "--output", str(out)],
        obj=SimpleNamespace(devices=object()),
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["summary"]["apps_scanned"] == 1
    printed = "\n".join(lines)
    assert "com.example.sideloaded" in printed
    assert "Scanned 1 apps" in printed
