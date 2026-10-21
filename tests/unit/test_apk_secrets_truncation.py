"""A bounded secret scan is an outcome, not silence.

``scan_archive_with_status`` stops at ``max_files`` (500 by default) candidates,
but the cap was never written to the ``AcquisitionLog`` the function already
holds, and the status came from whether a match was found. So an APK with 500
innocuous files and an AWS key in the 501st scanned as ``empty 0 0`` — status,
matches, errors — which is the same answer as an APK with no secrets at all
(SCAN_REPORT_Dfs_20261020.md, F-5).

These tests fix the three-way distinction the spec asks for: truncated without a
match is not ``empty``; complete without a match stays ``empty``; a match inside
the cap is reported as before.
"""

from __future__ import annotations

import pathlib
import zipfile

from dfs.core.acquisition import AcquisitionStatus
from dfs.modules.apk.secrets import scan_archive_with_status

AWS_KEY = b"key=AKIAIOSFODNN7EXAMPLE"
INNOCUOUS = b"hello world"

#: The scanner's default cap, restated so a change to the default is visible here.
DEFAULT_CAP = 500


def _archive(
    path: pathlib.Path,
    *,
    filler: int,
    secret_at: int | None = None,
) -> pathlib.Path:
    """Write an archive of *filler* innocuous entries, optionally with one secret.

    Entries are ordered as written, so ``secret_at=0`` is the first entry and
    ``secret_at=DEFAULT_CAP`` is the first entry past the cap.
    """
    with zipfile.ZipFile(path, "w") as archive:
        for index in range(filler):
            if index == secret_at:
                archive.writestr(f"assets/f{index:04d}.txt", AWS_KEY)
            else:
                archive.writestr(f"assets/f{index:04d}.txt", INNOCUOUS)
        if secret_at is not None and secret_at >= filler:
            archive.writestr("assets/zzz_last.txt", AWS_KEY)
    return path


def test_a_secret_past_the_cap_is_not_reported_as_an_empty_scan(tmp_path: pathlib.Path) -> None:
    apk = _archive(tmp_path / "capped.apk", filler=DEFAULT_CAP, secret_at=DEFAULT_CAP)

    result = scan_archive_with_status(apk)

    assert result.status is not AcquisitionStatus.EMPTY
    assert result.status is AcquisitionStatus.FAILED
    # The cap still stops the walk: the secret past it is not scanned.
    assert result.matches == []
    # ...and the truncation is recorded, naming the cap and where it stopped.
    assert len(result.acquisition_errors) == 1
    recorded = result.acquisition_errors[0]
    assert "cap" in recorded["operation"]
    assert str(DEFAULT_CAP) in recorded["error"]
    assert "zzz_last.txt" in recorded["source"]


def test_the_control_archive_without_a_secret_still_reports_empty(
    tmp_path: pathlib.Path,
) -> None:
    apk = _archive(tmp_path / "clean.apk", filler=DEFAULT_CAP)

    result = scan_archive_with_status(apk)

    assert result.status is AcquisitionStatus.EMPTY
    assert result.matches == []
    assert result.acquisition_errors == []


def test_a_secret_inside_the_cap_is_still_found(tmp_path: pathlib.Path) -> None:
    apk = _archive(tmp_path / "fine.apk", filler=DEFAULT_CAP, secret_at=3)

    result = scan_archive_with_status(apk)

    assert result.status is AcquisitionStatus.OK
    assert [match.provider for match in result.matches] == ["aws"]
    assert result.acquisition_errors == []


def test_the_cli_payload_carries_the_truncation(tmp_path: pathlib.Path) -> None:
    """The command that writes the case artifact must not drop the outcome.

    ``apk vulnerability`` builds its own payload from the report object, and it
    used to hand over 15 fields without ``secret_scan_status`` or
    ``acquisition_errors`` — so the JSON of a capped scan was shaped exactly
    like a clean one, and a case built from it reported a complete acquisition.
    """
    import json

    from click.testing import CliRunner

    import dfs_headless_cli.apk as cli
    from dfs.core.acquisition import AcquisitionStatus
    from dfs.modules.apk.vulnerability import ApkVulnerabilityReport

    report = ApkVulnerabilityReport(
        package="com.example",
        version_name="1",
        version_code="1",
        manifest_flags={},
        components={},
        uses_libraries=[],
        findings=[],
        permission_risk={},
        mastg={},
        cve={},
        cve_by_component={},
        cve_summary={},
        risk_summary={},
        string_analysis={},
        signing={},
        secret_scan_status=AcquisitionStatus.FAILED,
        acquisition_errors=[
            {
                "source": "capped.apk::assets/zzz_last.txt",
                "operation": "scan archive entry cap",
                "error": "SecretScanTruncated: entry cap of 500",
            }
        ],
    )
    apk = tmp_path / "capped.apk"
    apk.write_bytes(b"PK\\x03\\x04")
    output = tmp_path / "vulnerability.json"

    original = cli.vulnerability_report
    cli.vulnerability_report = lambda _path: report
    try:
        result = CliRunner().invoke(cli.apk, ["vulnerability", str(apk), "--output", str(output)])
    finally:
        cli.vulnerability_report = original

    assert result.exit_code == 0, result.output
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["secret_scan_status"] == "failed"
    assert payload["acquisition_errors"] == report.acquisition_errors


def test_the_cap_is_still_a_cap(tmp_path: pathlib.Path) -> None:
    """A smaller cap must stop the walk, not merely be recorded after it."""
    apk = _archive(tmp_path / "small_cap.apk", filler=5, secret_at=4)

    result = scan_archive_with_status(apk, max_files=2)

    assert result.matches == []
    assert result.acquisition_errors, "a walk that stopped early must say so"
    assert result.status is AcquisitionStatus.FAILED
