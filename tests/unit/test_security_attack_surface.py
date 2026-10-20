from __future__ import annotations

import json
import pathlib

from dfs.modules.security.attack_surface import assess_attack_surface


class _Devices:
    def __init__(self, outputs: dict[str, str]) -> None:
        self.outputs = outputs
        self.commands: list[str] = []

    def shell(self, serial: str, command: str, timeout_s: float = 30.0) -> str:
        assert serial == "SERIAL"
        self.commands.append(command)
        return self.outputs[command]


def test_assess_attack_surface_from_artifacts_builds_static_surface(tmp_path: pathlib.Path) -> None:
    artifacts = tmp_path / "apk_analysis.json"
    artifacts.write_text(
        json.dumps(
            {
                "manifest": {
                    "package": "com.example.app",
                    "components": {
                        "activities": [
                            {"name": "DeepLinkActivity", "exported": True, "permission": None}
                        ],
                        "interaction_analysis": {
                            "overlaps": [
                                {
                                    "scheme": "myapp",
                                    "components": ["DeepLinkActivity", "DeepLinkSecondary"],
                                }
                            ],
                            "permission_gaps": [
                                {"component": "DeepLinkActivity", "bucket": "activities"}
                            ],
                            "custom_scheme_overlaps": [
                                {
                                    "scheme": "myapp",
                                    "components": ["DeepLinkActivity", "DeepLinkSecondary"],
                                }
                            ],
                        },
                        "providers": [
                            {
                                "name": "ExampleProvider",
                                "exported": True,
                                "permission": None,
                                "authorities": ["com.example.provider"],
                                "read_permission": None,
                                "write_permission": None,
                                "grant_uri_permissions": True,
                            }
                        ],
                        "deeplinks": [
                            {"component": "DeepLinkActivity", "uri": "myapp://example/path"}
                        ],
                        "summary": {
                            "exported_total": 2,
                            "browsable_deeplink_total": 1,
                            "provider_weak_permission_total": 1,
                            "intent_filter_overlap_total": 1,
                            "component_permission_gap_total": 1,
                        },
                    },
                }
            }
        ),
        encoding="utf-8",
    )

    report = assess_attack_surface(None, artifacts_path=artifacts)

    assert report["package"] == "com.example.app"
    assert report["surface"]["summary"]["exported_total"] == 2
    assert report["surface"]["summary"]["browsable_deeplink_total"] == 1
    assert report["surface"]["summary"]["provider_weak_permission_total"] == 1
    assert report["static_analysis"]["review_queue"]
    assert report["surface"]["summary"]["component_permission_gap_total"] == 1
    assert report["surface"]["component_clusters"]["provider"]
    finding_ids = {finding["id"] for finding in report["findings"]}
    assert "exported_components" in finding_ids
    assert "browsable_deeplinks" in finding_ids
    assert "weak_exported_provider" in finding_ids
    assert "intent_filter_overlap" in finding_ids
    assert "component_permission_gap" in finding_ids
    assert report["risk_summary"]["level"] in {"medium", "high"}
    assert report["risk_summary"]["score_breakdown"]
    assert set(report["mastg"]["mastg_ids"]) >= {"MSTG-PLATFORM-3", "MSTG-PLATFORM-8"}
    assert "M1: Improper Platform Usage" in report["mastg"]["owasp_categories"]


def test_assess_attack_surface_runs_safe_live_probes(tmp_path: pathlib.Path) -> None:
    artifacts = tmp_path / "apk_analysis.json"
    artifacts.write_text(
        json.dumps(
            {
                "manifest": {
                    "package": "com.example.app",
                    "components": {
                        "providers": [
                            {
                                "name": "ExampleProvider",
                                "exported": True,
                                "authorities": ["com.example.provider"],
                                "read_permission": None,
                                "write_permission": None,
                                "grant_uri_permissions": True,
                            }
                        ],
                        "activities": [
                            {
                                "name": "DeepLinkActivity",
                                "exported": True,
                                "permission": None,
                                "actions": ["android.intent.action.VIEW"],
                                "probe_uri": "myapp://example/path",
                            }
                        ],
                        "deeplinks": [
                            {"component": "DeepLinkActivity", "uri": "myapp://example/path"}
                        ],
                        "interaction_analysis": {
                            "permission_gaps": [
                                {"component": "DeepLinkActivity", "bucket": "activities"}
                            ]
                        },
                    },
                }
            }
        ),
        encoding="utf-8",
    )
    devices = _Devices(
        {
            "pm path com.example.app": "package:/data/app/com.example.app/base.apk\n",
            "cmd package query-activities -a android.intent.action.VIEW -d myapp://example/path": "com.example.app/.DeepLinkActivity\n",
            "cmd package query-activities --brief -a android.intent.action.VIEW -d myapp://example/path": "com.example.app/.DeepLinkActivity\n",
            "cmd package resolve-activity --brief -n com.example.app/DeepLinkActivity": "com.example.app/.DeepLinkActivity\n",
            "dumpsys package com.example.app | grep -F ExampleProvider": "com.example.app/.ExampleProvider\n",
        }
    )

    report = assess_attack_surface(devices, serial="SERIAL", artifacts_path=artifacts)

    assert report["probe_results"]["attempted"] is True
    assert report["probe_results"]["package_present"] is True
    assert report["probe_results"]["summary"]["deeplink_resolved_total"] == 1
    assert report["probe_results"]["summary"]["provider_resolved_total"] == 1
    assert report["probe_results"]["summary"]["component_permission_gap_total"] == 1
    assert report["live_analysis"]["review_queue"]
    finding_ids = {finding["id"] for finding in report["findings"]}
    assert "live_deeplink_resolution" in finding_ids
    assert "live_provider_resolution" in finding_ids
    assert "live_component_permission_gap" in finding_ids
    assert report["risk_summary"]["exploitability"] == "high"
    assert report["risk_summary"]["evidence_strength"] == "strong"


class _RecordingDevices:
    """Device stub that records issued commands and returns canned output."""

    def __init__(self, outputs: dict[str, str] | None = None) -> None:
        self.outputs = outputs or {}
        self.commands: list[str] = []

    def shell(self, serial: str, command: str, timeout_s: float = 30.0) -> str:
        assert serial == "SERIAL"
        self.commands.append(command)
        return self.outputs.get(command, "")


def _component_fixture(tmp_path: pathlib.Path) -> pathlib.Path:
    artifacts = tmp_path / "apk_analysis.json"
    artifacts.write_text(
        json.dumps(
            {
                "manifest": {
                    "package": "com.example.app",
                    "components": {
                        "activities": [
                            {"name": "MainActivity", "exported": True, "permission": None}
                        ],
                        "services": [{"name": "MyService", "exported": True, "permission": None}],
                        "receivers": [{"name": "MyReceiver", "exported": True, "permission": None}],
                        "providers": [
                            {
                                "name": "com.example.app.MyProvider",
                                "exported": True,
                                "authorities": ["com.example.provider"],
                                "read_permission": None,
                                "write_permission": None,
                            }
                        ],
                        "deeplinks": [{"component": "MainActivity", "uri": "myapp://example/path"}],
                    },
                }
            }
        ),
        encoding="utf-8",
    )
    return artifacts


def test_live_probes_use_supported_cmd_package_subcommands(tmp_path: pathlib.Path) -> None:
    artifacts = _component_fixture(tmp_path)
    devices = _RecordingDevices(
        {"pm path com.example.app": "package:/data/app/com.example.app/base.apk\n"}
    )

    report = assess_attack_surface(devices, serial="SERIAL", artifacts_path=artifacts)
    joined = "\n".join(devices.commands)

    # Subcommands absent from modern `cmd package` must never be issued.
    assert "query-intent-" not in joined
    assert "resolve-service" not in joined
    assert "resolve-content-provider" not in joined

    # `-n` requires the pkg/.Class form and providers resolve via the package dump.
    assert "cmd package resolve-activity --brief -n com.example.app/.MainActivity" in joined
    assert "cmd package query-services --brief -n com.example.app/.MyService" in joined
    assert "cmd package query-receivers --brief -n com.example.app/.MyReceiver" in joined
    assert "dumpsys package com.example.app | grep -F com.example.app.MyProvider" in joined

    types = {item["type"] for item in report["surface"]["exported_components"]}
    assert types == {"activity", "service", "receiver", "provider"}


def test_component_ref_renders_slash_form() -> None:
    from dfs.modules.security._attack_surface_live import _component_ref

    assert (
        _component_ref("com.example.app", "com.example.app.MainActivity")
        == "com.example.app/.MainActivity"
    )
    assert (
        _component_ref("com.example.app", "androidx.work.SystemJobService")
        == "com.example.app/androidx.work.SystemJobService"
    )
    assert (
        _component_ref("com.example.app", "com.example.app/.Already") == "com.example.app/.Already"
    )
    assert _component_ref("com.example.app", "MainActivity") == "com.example.app/.MainActivity"


class _PullDevices:
    """Device stub for live-only runs: exposes pm path, pull, and has_root."""

    def __init__(self, *, pull_error: str | None = None) -> None:
        self.commands: list[str] = []
        self.pulled_remote = ""
        self._pull_error = pull_error

    def shell(self, serial: str, command: str, timeout_s: float = 30.0) -> str:
        assert serial == "SERIAL"
        self.commands.append(command)
        if command.startswith("pm path "):
            return "package:/data/app/com.example.app/base.apk\n"
        return ""

    def pull(self, serial: str, remote: str, local: pathlib.Path, timeout_s: float = 120.0) -> None:
        self.pulled_remote = remote
        if self._pull_error is not None:
            raise RuntimeError(self._pull_error)
        local.write_bytes(b"apk-bytes")

    def has_root(self, serial: str) -> bool:
        return False


def _stub_manifest_parser(monkeypatch, tmp_path: pathlib.Path) -> None:
    manifest = {
        "package": "com.example.app",
        "components": {
            "activities": [{"name": "MainActivity", "exported": True, "permission": None}],
            "deeplinks": [{"component": "MainActivity", "uri": "myapp://example/path"}],
        },
    }
    monkeypatch.setattr(
        "dfs.modules.security._attack_surface_static.parse_apk_manifest",
        lambda path: manifest,
    )


def test_live_only_run_pulls_apk_from_device(tmp_path, monkeypatch) -> None:
    _stub_manifest_parser(monkeypatch, tmp_path)
    pulled = tmp_path / "pulled.apk"
    moved: list[pathlib.Path] = []

    def _fake_pull(devices, serial, package, *, timeout_s=180.0):
        pulled.write_bytes(b"apk-bytes")
        moved.append(pulled)
        return pulled

    monkeypatch.setattr(
        "dfs.modules.security._attack_surface_report.pull_apk_from_device", _fake_pull
    )

    devices = _PullDevices()
    report = assess_attack_surface(devices, package="com.example.app", serial="SERIAL")

    assert report["device_pull"]["attempted"] is True
    assert report["device_pull"]["succeeded"] is True
    assert report["assessment_scope"]["source_kind"] == "device-pull"
    assert report["assessment_scope"]["static"] is True
    assert report["inputs"]["pulled_from_device"] is True
    assert report["inputs"]["apk_path"] is None
    # Static findings feed the live probes instead of yielding an empty surface.
    assert report["surface"]["summary"]["activity_exported_total"] == 1
    assert report["live_analysis"]["summary"]["deeplink_probe_total"] == 1
    # The pulled copy is not retained after analysis.
    assert moved and not pulled.exists()


def test_live_only_run_without_pullable_apk_degrades_gracefully(tmp_path, monkeypatch) -> None:
    _stub_manifest_parser(monkeypatch, tmp_path)
    monkeypatch.setattr(
        "dfs.modules.security._attack_surface_report.pull_apk_from_device",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("permission denied")),
    )

    devices = _PullDevices(pull_error="permission denied")
    report = assess_attack_surface(devices, package="com.example.app", serial="SERIAL")

    assert report["device_pull"]["attempted"] is True
    assert report["device_pull"]["succeeded"] is False
    assert report["device_pull"]["error"] == "permission denied"
    assert report["assessment_scope"]["static"] is False
    assert report["assessment_scope"]["live"] is True
    assert any(
        "Static manifest analysis unavailable" in note
        for note in report["review_guide"]["next_steps"]
    )


def test_local_apk_suppresses_device_pull(tmp_path, monkeypatch) -> None:
    _stub_manifest_parser(monkeypatch, tmp_path)
    calls: list[tuple] = []

    def _fake_pull(*args, **kwargs):
        calls.append(args)
        raise AssertionError("device pull must not run when --apk is provided")

    monkeypatch.setattr(
        "dfs.modules.security._attack_surface_report.pull_apk_from_device", _fake_pull
    )

    apk = tmp_path / "local.apk"
    apk.write_bytes(b"apk-bytes")
    report = assess_attack_surface(_PullDevices(), package="com.example.app", apk_path=apk)

    assert calls == []
    assert report["device_pull"]["attempted"] is False
    assert report["inputs"]["apk_path"] == str(apk)
    assert report["assessment_scope"]["source_kind"] == "apk"
