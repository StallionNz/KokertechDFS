"""A bundle that points outside itself must not verify as if it carried the bytes.

Before the registration guard, a path outside the case was stored absolute, so
the case verified on the machine that wrote it and a re-hash read whatever sat
at that path now. The verdict said ``verified`` either way (scan F-10). These
tests keep a *legacy* case — one written before the guard — honest: such an
entry is reported as not verifiable inside the bundle.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import pathlib

from dfs.core._case_reporting import case_evidence_inventory, case_integrity_report
from dfs.core.case import (
    CaseArtifact,
    CaseStore,
    create_case_workspace,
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


def _register_legacy_outside_artifact(case_dir: pathlib.Path, outside: pathlib.Path) -> None:
    """Write the manifest entry a pre-guard registration used to produce.

    Registration refuses this now, so the only way to obtain the shape a legacy
    bundle can hold is to write the entry the way the old code did.
    """
    resolved = outside.resolve()
    sha256, size_bytes = sha256_file(resolved)
    created_at = dt.datetime.now(dt.UTC).isoformat()
    manifest = load_case_manifest(case_dir)
    store = CaseStore.open(case_dir)
    artifact = CaseArtifact(
        artifact_id=store.allocate_id("artifact", prefix="artifact"),
        path=str(resolved),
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
