"""The manifest-default findings, on a real APK that androguard parses.

`test_apk_manifest_defaults.py` pins `findings_from_manifest` on a manifest dict
the test writes itself. That is the right level for the defaulting rule, but it
cannot show that the rule fires on a manifest the analysis actually read: the
dict could have been produced by anything.

So this module opens a real APK — `tests/fixtures/apk/manifest_defaults.apk`, a
genuine zip holding a binary `AndroidManifest.xml` (AXML) that declares
`minSdkVersion 21` and `targetSdkVersion 27` and neither `allowBackup` nor
`usesCleartextTraffic` — and reads the findings out of `analyze_apk`, the
function the CLI and the GUI both call.

Two things are asserted that the dict test cannot: the manifest was parsed (so
the finding did not come from the "manifest unreadable" branch), and the
declared attributes really are absent from the parsed XML (so the finding came
from the platform default rather than from a declared value).
"""

from __future__ import annotations

import pathlib
import zipfile

import pytest

pytest.importorskip("androguard", reason="the apk extra is not installed")

from tests.fixtures.apk.build_manifest_defaults_apk import (  # noqa: E402
    FIXTURE_PATH,
    write_fixture,
)


def _findings_by_id(apk_path: pathlib.Path) -> dict[str, object]:
    from dfs.modules.apk.static_analysis import analyze_apk

    report = analyze_apk(apk_path)
    return {finding.id: finding for finding in report.findings}


def _members(apk_path: pathlib.Path) -> dict[str, bytes]:
    with zipfile.ZipFile(apk_path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def test_the_committed_fixture_is_what_the_builder_produces(tmp_path: pathlib.Path) -> None:
    """A fixture nobody can rebuild is an opaque binary, not evidence.

    The comparison is per member, not of the archive bytes: deflate output
    depends on the zlib the interpreter links, so a whole-file comparison
    measured the compressor and failed on the 3.12 gate while the manifest — the
    part that matters — was identical.
    """
    assert FIXTURE_PATH.is_file(), "the committed fixture is missing; run the builder"
    rebuilt = write_fixture(tmp_path / "rebuilt.apk")

    assert _members(rebuilt) == _members(FIXTURE_PATH), (
        "the committed APK drifted from build_manifest_defaults_apk.py"
    )


def test_the_fixture_is_a_real_apk_with_a_binary_manifest() -> None:
    """Guard the guard: a text manifest would exercise the parse-failure branch."""
    with zipfile.ZipFile(FIXTURE_PATH) as archive:
        names = set(archive.namelist())
        manifest = archive.read("AndroidManifest.xml")

    assert {"AndroidManifest.xml", "classes.dex"} <= names
    assert manifest.startswith(b"\x03\x00\x08\x00"), "AXML files begin with the XML chunk header"


def test_a_manifest_declaring_neither_flag_reports_both_platform_defaults() -> None:
    findings = _findings_by_id(FIXTURE_PATH)

    assert "allow_backup" in findings, (
        "android:allowBackup defaults to true on every targetSdk; an absent "
        "attribute used to produce no finding at all"
    )
    allow_backup = findings["allow_backup"]
    assert allow_backup.details == {"allowBackup": None, "defaulted": True}  # type: ignore[attr-defined]
    assert allow_backup.severity == "medium"  # type: ignore[attr-defined]

    assert "cleartext" in findings, "cleartext defaults to true below targetSdk 28"
    cleartext = findings["cleartext"]
    assert cleartext.details == {  # type: ignore[attr-defined]
        "usesCleartextTraffic": None,
        "target_sdk": 27,
        "defaulted": True,
    }


def test_the_findings_come_from_the_default_and_not_from_a_declared_attribute() -> None:
    """The distinction the whole track rests on: parsed, and declaring nothing."""
    from dfs.modules.apk.decompile import parse_apk_manifest

    manifest = parse_apk_manifest(FIXTURE_PATH)

    # Parsed: manifest_flags exists only when the XML was read and the
    # <application> node was found.
    assert isinstance(manifest.get("manifest_flags"), dict)
    assert "allowBackup" not in (manifest.get("manifest_xml") or "")
    assert "usesCleartextTraffic" not in (manifest.get("manifest_xml") or "")
    assert manifest["sdk"]["target"] == "27"
    assert manifest["allow_backup"] is None
    assert manifest["uses_cleartext_traffic"] is None


def test_the_cli_payload_carries_the_defaulted_findings(tmp_path: pathlib.Path) -> None:
    """`apk analyze` writes the findings into its JSON; the operator reads there."""
    import json

    from click.testing import CliRunner

    from dfs_headless_cli.apk import apk

    out = tmp_path / "analysis.json"
    result = CliRunner().invoke(apk, ["analyze", str(FIXTURE_PATH), "--output", str(out)])

    assert result.exit_code == 0, result.output
    payload = json.loads(out.read_text(encoding="utf-8"))
    by_id = {finding["id"]: finding for finding in payload["findings"]}
    assert by_id["allow_backup"]["details"]["defaulted"] is True
    assert by_id["cleartext"]["details"]["defaulted"] is True
    assert by_id["cleartext"]["details"]["target_sdk"] == 27
