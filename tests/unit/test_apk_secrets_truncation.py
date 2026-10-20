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


def test_the_cap_is_still_a_cap(tmp_path: pathlib.Path) -> None:
    """A smaller cap must stop the walk, not merely be recorded after it."""
    apk = _archive(tmp_path / "small_cap.apk", filler=5, secret_at=4)

    result = scan_archive_with_status(apk, max_files=2)

    assert result.matches == []
    assert result.acquisition_errors, "a walk that stopped early must say so"
    assert result.status is AcquisitionStatus.FAILED
