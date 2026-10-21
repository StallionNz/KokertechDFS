"""A hostile archive must not be able to size the scan's allocation.

``scan_archive_with_status`` bounded how many entries it read (500) and nothing
about how large one entry was: ``z.read(name)`` decompressed whatever the APK
declared. One deflated entry that expands to gigabytes is the classic zip-bomb
shape, and an APK is untrusted by definition (scan F-3).
"""

from __future__ import annotations

import pathlib
import zipfile

import pytest

from dfs.core.acquisition import AcquisitionStatus
from dfs.modules.apk import secrets

AWS_KEY = b"key=AKIAIOSFODNN7EXAMPLE"


def _archive(path: pathlib.Path, entries: dict[str, bytes]) -> pathlib.Path:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, payload in entries.items():
            archive.writestr(name, payload)
    return path


def test_a_nine_megabyte_entry_is_not_read(tmp_path: pathlib.Path) -> None:
    """The defect, at the shipped ceiling and without touching the constant.

    Against the previous code this returns the AWS match: the whole entry was
    decompressed and scanned.
    """
    payload = AWS_KEY + b"\n" + b"x" * (9 * 1024 * 1024)
    apk = _archive(tmp_path / "bomb.apk", {"assets/big.txt": payload})

    result = secrets.scan_archive_with_status(apk)

    assert result.matches == []
    assert result.status is AcquisitionStatus.FAILED
    assert result.acquisition_errors
    assert "size cap" in result.acquisition_errors[0]["operation"]


def test_an_entry_over_the_ceiling_is_skipped_and_recorded(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(secrets, "MAX_ENTRY_BYTES", 1024)
    apk = _archive(tmp_path / "bomb.apk", {"assets/big.txt": AWS_KEY + b"x" * 4096})

    result = secrets.scan_archive_with_status(apk)

    assert result.matches == []
    assert result.status is AcquisitionStatus.FAILED
    assert len(result.acquisition_errors) == 1
    recorded = result.acquisition_errors[0]
    assert recorded["operation"] == "scan archive entry size cap"
    assert "big.txt" in recorded["source"]
    assert "4096" in recorded["error"] or "ceiling" in recorded["error"]


def test_an_entry_under_the_ceiling_is_still_scanned(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(secrets, "MAX_ENTRY_BYTES", 1024)
    apk = _archive(tmp_path / "small.apk", {"assets/small.txt": AWS_KEY})

    result = secrets.scan_archive_with_status(apk)

    assert [match.provider for match in result.matches] == ["aws"]
    assert result.status is AcquisitionStatus.OK
    assert result.acquisition_errors == []


def test_a_clean_archive_with_an_oversized_entry_is_not_empty(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A skip is an outcome, not an absence: "not scanned" is not "no secrets"."""
    monkeypatch.setattr(secrets, "MAX_ENTRY_BYTES", 1024)
    apk = _archive(tmp_path / "clean_big.apk", {"assets/notes.txt": b"x" * 2048})

    result = secrets.scan_archive_with_status(apk)

    assert result.matches == []
    assert result.status is AcquisitionStatus.FAILED
    assert result.acquisition_errors


def test_the_default_ceiling_is_a_stated_number() -> None:
    assert secrets.MAX_ENTRY_BYTES == 8 * 1024 * 1024
