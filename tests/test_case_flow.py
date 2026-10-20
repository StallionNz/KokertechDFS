"""Tests for the engine-backed GUI case creation adapter."""

from __future__ import annotations

import json
from pathlib import Path


def test_create_case_creator_creates_engine_workspace(tmp_path: Path):
    from kokertechdfs.case_flow import create_case_creator

    creator = create_case_creator(
        base_dir=tmp_path,
        examiner="Test Examiner",
        title="APK Investigation",
        id_factory=lambda: "CASE-TEST-001",
    )

    active_case = creator()

    assert active_case.case_id == "CASE-TEST-001"
    assert active_case.label == "APK Investigation"
    assert active_case.case_dir == tmp_path / "CASE-TEST-001"
    manifest_path = active_case.case_dir / "case_manifest.json"
    assert manifest_path.exists()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["case_id"] == "CASE-TEST-001"
    assert manifest["examiner"] == "Test Examiner"
    assert manifest["title"] == "APK Investigation"
    assert (active_case.case_dir / "case_store.sqlite3").exists()


def test_create_case_creator_does_not_reuse_case_directory(tmp_path: Path):
    from kokertechdfs.case_flow import create_case_creator

    ids = iter(("CASE-001", "CASE-002"))
    creator = create_case_creator(base_dir=tmp_path, id_factory=lambda: next(ids))

    first = creator()
    second = creator()

    assert first.case_dir != second.case_dir
    assert first.case_dir.exists()
    assert second.case_dir.exists()
