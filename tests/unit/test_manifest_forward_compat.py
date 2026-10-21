"""A record written by a newer build must still open.

Rebuilding a case from `case_manifest.json` passed every key through as a
dataclass argument, so one unknown field raised `TypeError` and the case would
not open at all.
"""

from __future__ import annotations

import json
import pathlib
import shutil

from dfs.core.case import create_case_workspace, load_case_manifest, register_case_artifact


def _manifest_only_copy(tmp_path: pathlib.Path) -> pathlib.Path:
    """Create a case, then keep only its manifest (the bundle-import shape)."""
    source = tmp_path / "source"
    create_case_workspace(case_dir=source, case_id="CASE-FWD", examiner="Examiner", title="Forward")
    artifact = source / "evidence" / "file.bin"
    artifact.write_bytes(b"evidence")
    register_case_artifact(
        case_dir=source, path=artifact, category="forensics-dump", source_command="demo"
    )

    imported = tmp_path / "imported"
    imported.mkdir()
    shutil.copy2(source / "case_manifest.json", imported / "case_manifest.json")
    return imported


def test_an_unknown_top_level_field_does_not_stop_the_case_opening(
    tmp_path: pathlib.Path,
) -> None:
    case_dir = _manifest_only_copy(tmp_path)
    manifest = json.loads((case_dir / "case_manifest.json").read_text(encoding="utf-8"))
    manifest["field_added_later"] = {"schema": 5}
    (case_dir / "case_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    loaded = load_case_manifest(case_dir)

    assert loaded.case_id == "CASE-FWD"
    assert len(loaded.artifacts) == 1


def test_an_unknown_artifact_field_does_not_stop_the_case_opening(
    tmp_path: pathlib.Path,
) -> None:
    case_dir = _manifest_only_copy(tmp_path)
    manifest = json.loads((case_dir / "case_manifest.json").read_text(encoding="utf-8"))
    manifest["artifacts"][0]["collected_by"] = "future build"
    (case_dir / "case_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    loaded = load_case_manifest(case_dir)

    assert loaded.artifacts[0].category == "forensics-dump"
