"""A bundle that points outside itself must not verify as if it carried the bytes.

Before the registration guard, a path outside the case was stored absolute, so
the case verified on the machine that wrote it and a re-hash read whatever sat
at that path now. The verdict said ``verified`` either way (scan F-10). These
tests keep a *legacy* case — one written before the guard — honest: such an
entry is reported as not verifiable inside the bundle.

The relative form is the second half (scan F-14). ``_stored_outside_case`` only
looked at absolute paths, so ``../../other-case/evidence.bin`` was joined to the
case, hashed, reported ``verified``, and zipped into a bundle whose name says it
is self-contained — although the bytes belong to another case.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import os
import pathlib
import zipfile

from dfs.core._case_reporting import case_evidence_inventory, case_integrity_report
from dfs.core.case import (
    CaseArtifact,
    CaseStore,
    create_case_workspace,
    export_case_bundle,
    load_case_manifest,
    register_case_artifact,
)
from dfs.core.hashing import sha256_file


def _case(tmp_path: pathlib.Path) -> pathlib.Path:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-EXT", examiner="Examiner", title="External"
    )
    return case_dir


def _register_legacy_artifact(
    case_dir: pathlib.Path, *, recorded_path: str, source: pathlib.Path
) -> CaseArtifact:
    """Write a manifest entry with a recorded path registration would refuse.

    Registration refuses these now, so the only way to obtain the shape a legacy
    or hand-edited bundle can hold is to write the entry the way the old code
    did.
    """
    resolved = source.resolve()
    sha256, size_bytes = sha256_file(resolved)
    created_at = dt.datetime.now(dt.UTC).isoformat()
    manifest = load_case_manifest(case_dir)
    store = CaseStore.open(case_dir)
    artifact = CaseArtifact(
        artifact_id=store.allocate_id("artifact", prefix="artifact"),
        path=recorded_path,
        category="derived",
        source_command="demo",
        sha256=sha256,
        size_bytes=size_bytes,
        created_at_utc=created_at,
        description="Artifact recorded outside the case root.",
    )
    store.persist_artifact(
        artifact,
        case_updated_at_utc=created_at,
        event_type="artifact.created",
        snapshot=dataclasses.replace(
            manifest, updated_at_utc=created_at, artifacts=[*manifest.artifacts, artifact]
        ),
    )
    return artifact


def _register_legacy_outside_artifact(case_dir: pathlib.Path, outside: pathlib.Path) -> None:
    """The absolute form: what a pre-guard registration used to store."""
    _register_legacy_artifact(case_dir, recorded_path=str(outside.resolve()), source=outside)


def _register_legacy_relative_escape(case_dir: pathlib.Path, outside: pathlib.Path) -> CaseArtifact:
    """The relative form: a path that climbs out of the case with ``..``."""
    recorded = os.path.relpath(outside.resolve(), case_dir.resolve()).replace(os.sep, "/")
    assert recorded.startswith("../"), recorded
    return _register_legacy_artifact(case_dir, recorded_path=recorded, source=outside)


def test_an_artifact_outside_the_case_is_not_verified(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)
    outside = tmp_path / "export.csv"
    outside.write_text("a,b\n", encoding="utf-8")
    _register_legacy_outside_artifact(case_dir, outside)

    rows = case_evidence_inventory(case_dir)

    assert [row["status"] for row in rows] == ["external"]


def test_the_report_says_unverified_and_counts_the_external_artifact(
    tmp_path: pathlib.Path,
) -> None:
    case_dir = _case(tmp_path)
    outside = tmp_path / "export.csv"
    outside.write_text("a,b\n", encoding="utf-8")
    _register_legacy_outside_artifact(case_dir, outside)

    report = case_integrity_report(case_dir)

    assert report["summary"]["external_count"] == 1
    assert report["summary"]["verified_count"] == 0
    assert report["summary"]["custody_chain_status"] == "unverified"
    assert report["summary"]["case_record_status"] == "unverified"
    # The advisory must name the bundle problem, not blame the audit trail: the
    # trail is intact here, and "audit trail unavailable" would be a false claim.
    assert "outside the case" in report["advisory"]
    assert "audit trail" not in report["advisory"]


def _escaping_case(tmp_path: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path, CaseArtifact]:
    case_dir = _case(tmp_path)
    outside = tmp_path / "other-case" / "evidence.bin"
    outside.parent.mkdir()
    outside.write_bytes(b"another case's evidence")
    artifact = _register_legacy_relative_escape(case_dir, outside)
    return case_dir, outside, artifact


def test_a_relative_path_that_escapes_the_case_is_not_verified(tmp_path: pathlib.Path) -> None:
    """`_stored_outside_case` returned False for every relative path (F-14a)."""
    case_dir, _outside, _artifact = _escaping_case(tmp_path)

    rows = case_evidence_inventory(case_dir)

    assert [row["status"] for row in rows] == ["external"]
    assert rows[0]["current_sha256"] is None
    assert rows[0]["exists"] is True


def test_the_report_does_not_verify_a_case_whose_entry_escapes(tmp_path: pathlib.Path) -> None:
    """The verdict must not say `verified` for bytes the case does not hold (R2)."""
    case_dir, _outside, _artifact = _escaping_case(tmp_path)

    report = case_integrity_report(case_dir)

    assert report["summary"]["external_count"] == 1
    assert report["summary"]["verified_count"] == 0
    assert "outside the case" in report["advisory"]


def test_the_bundle_omits_and_names_an_entry_that_escapes(tmp_path: pathlib.Path) -> None:
    """A bundle that ships the bytes contradicts its own name (F-14c)."""
    case_dir, outside, artifact = _escaping_case(tmp_path)
    output = tmp_path / "bundle.zip"

    payload = export_case_bundle(
        case_dir=case_dir, output_path=output, include_registered_artifacts=True
    )

    assert payload["outside_registered_artifacts"] == [
        {"artifact_id": artifact.artifact_id, "path": artifact.path}
    ]
    assert payload["included_artifact_ids"] == []
    assert payload["missing_registered_artifacts"] == []
    assert outside.read_bytes() == b"another case's evidence"
    assert outside.read_bytes() not in output.read_bytes()
    names = zipfile.ZipFile(output).namelist()
    assert not any(name.endswith("evidence.bin") for name in names), names


def test_an_artifact_inside_the_case_still_verifies(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)
    inside = case_dir / "evidence" / "capture.bin"
    inside.write_bytes(b"evidence")
    register_case_artifact(
        case_dir=case_dir, path=inside, category="forensics-dump", source_command="demo"
    )

    report = case_integrity_report(case_dir)

    assert report["summary"]["external_count"] == 0
    assert report["summary"]["verified_count"] == 1
    assert report["summary"]["custody_chain_status"] == "verified"
