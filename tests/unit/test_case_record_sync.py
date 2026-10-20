"""The case store is the record; ``case_manifest.json`` is a derived copy.

The snapshot is rewritten after every mutation, so the two agree in normal
operation.  These tests pin the cases where they do not: a mutated file, a
missing file, and a bundle export that would otherwise ship a record the store
does not corroborate.
"""

from __future__ import annotations

import json
import pathlib

import pytest

from dfs.core._case_common import create_case_workspace
from dfs.core._case_reporting import (
    case_integrity_report,
    case_record_sync_status,
    export_case_bundle,
)
from dfs.core.exceptions import ReportingError


def _case(tmp_path: pathlib.Path) -> pathlib.Path:
    return create_case_workspace(
        case_dir=tmp_path / "case",
        case_id="CASE-2026-001",
        examiner="examiner@example.com",
        title="Record sync",
    )


def test_a_fresh_case_record_is_in_sync(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)

    status = case_record_sync_status(case_dir)

    assert status["in_sync"] is True, status
    assert pathlib.Path(status["path"]).is_file()


def test_an_edited_record_is_reported_as_out_of_sync(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)
    record_path = case_dir / "case_manifest.json"
    record = json.loads(record_path.read_text(encoding="utf-8"))
    record["title"] = "Edited outside the store"
    record_path.write_text(json.dumps(record, indent=2, sort_keys=True), encoding="utf-8")

    status = case_record_sync_status(case_dir)

    assert status["in_sync"] is False
    assert "does not match the case store" in status["reason"]
    assert case_integrity_report(case_dir)["record"]["in_sync"] is False


def test_a_missing_record_is_reported(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)
    (case_dir / "case_manifest.json").unlink()

    status = case_record_sync_status(case_dir)

    assert status["in_sync"] is False
    assert "missing" in status["reason"]


def test_export_refuses_an_out_of_sync_record(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)
    record_path = case_dir / "case_manifest.json"
    record = json.loads(record_path.read_text(encoding="utf-8"))
    record["examiner"] = "someone else"
    record_path.write_text(json.dumps(record, indent=2, sort_keys=True), encoding="utf-8")

    with pytest.raises(ReportingError, match="disagrees with the case store"):
        export_case_bundle(case_dir=case_dir, output_path=tmp_path / "bundle.zip")
    assert not (tmp_path / "bundle.zip").exists()


def test_export_proceeds_when_the_record_is_in_sync(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)

    payload = export_case_bundle(case_dir=case_dir, output_path=tmp_path / "bundle.zip")

    assert (tmp_path / "bundle.zip").is_file()
    assert payload["case_id"] == "CASE-2026-001"
