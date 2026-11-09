"""A case bundle must never follow a symlink out of the case.

``_add_path_to_zip`` walks ``logs/`` and ``reports/`` and wrote every entry for
which ``is_file()`` was true. A symlink to a file answers that with true, so a
link planted in ``logs/`` shipped the target's bytes under a case-internal
member name, while registered artifacts resolving outside the case were already
refused. The walk now skips and records any link.
"""

from __future__ import annotations

import os
import pathlib
import zipfile

import pytest

from dfs.core._case_common import create_case_workspace
from dfs.core._case_reporting import export_case_bundle


def _case_with_links(tmp_path: pathlib.Path) -> tuple[pathlib.Path, str]:
    case_dir = create_case_workspace(
        case_dir=tmp_path / "case",
        case_id="CASE-LINK",
        examiner="examiner@example.com",
        title="Links",
    )
    (case_dir / "logs" / "normal.log").write_text("ordinary log\n", encoding="utf-8")
    (case_dir / "reports" / "report.txt").write_text("ordinary report\n", encoding="utf-8")
    outside = tmp_path / "outside_secret.txt"
    outside.write_text("OUTSIDE-SECRET-MARKER\n", encoding="utf-8")
    try:
        os.symlink(outside, case_dir / "logs" / "leaked.txt")
    except (OSError, NotImplementedError) as exc:  # pragma: no cover - host policy
        pytest.skip(f"symlink unavailable on this host: {exc}")
    return case_dir, "OUTSIDE-SECRET-MARKER"


def test_a_symlink_out_of_the_case_is_skipped_and_named(tmp_path: pathlib.Path) -> None:
    case_dir, marker = _case_with_links(tmp_path)
    bundle = case_dir / "exports" / "bundle.zip"

    payload = export_case_bundle(case_dir=case_dir, output_path=bundle)

    with zipfile.ZipFile(bundle) as archive:
        names = archive.namelist()
        assert not any(marker.encode() in archive.read(name) for name in names)
    assert any(name == "CASE-LINK/logs/normal.log" for name in names)
    assert all("outside_secret" not in name for name in names)
    assert [row["path"] for row in payload["skipped_links"]] == ["logs/leaked.txt"]
    assert payload["skipped_links"][0]["reason"] == "symlink"


def test_an_in_case_symlink_is_recorded_instead_of_duplicated(tmp_path: pathlib.Path) -> None:
    case_dir = create_case_workspace(
        case_dir=tmp_path / "case2",
        case_id="CASE-LINK-2",
        examiner="examiner@example.com",
        title="Links",
    )
    (case_dir / "reports" / "report.txt").write_text("report\n", encoding="utf-8")
    try:
        os.symlink(case_dir / "reports" / "report.txt", case_dir / "logs" / "inside_link.txt")
    except (OSError, NotImplementedError) as exc:  # pragma: no cover - host policy
        pytest.skip(f"symlink unavailable on this host: {exc}")
    bundle = case_dir / "exports" / "bundle.zip"

    payload = export_case_bundle(case_dir=case_dir, output_path=bundle)

    with zipfile.ZipFile(bundle) as archive:
        names = archive.namelist()
    assert names.count("CASE-LINK-2/reports/report.txt") == 1
    assert [row["path"] for row in payload["skipped_links"]] == ["logs/inside_link.txt"]
