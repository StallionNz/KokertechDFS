"""The custody verdict must describe the evidence, not the log just built.

Measured 2026-10-20 (`SCAN_REPORT_Dfs_20261020.md`, F-1): a case whose artifact
bytes were replaced reported ``modified_count=1`` and
``custody_chain_status=verified`` at the same time, so a report could print
"Chain of custody: verified" over evidence that had drifted. The entry-hash
verification is still useful — it proves the generated log is internally
consistent — but it must not be the source of the evidence verdict.
"""

from __future__ import annotations

import pathlib

from dfs.core._case_artifacts import register_case_artifact
from dfs.core._case_common import create_case_workspace
from dfs.core._case_reporting import case_integrity_report


def _case_with_one_artifact(
    tmp_path: pathlib.Path,
) -> tuple[pathlib.Path, pathlib.Path]:
    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="C-1", examiner="ex", title="t")
    artifact = case_dir / "evidence" / "dump.bin"
    artifact.write_bytes(b"original evidence bytes")
    register_case_artifact(
        case_dir=case_dir,
        path=artifact,
        category="evidence",
        source_command="pull",
    )
    return case_dir, artifact


def test_an_untouched_case_verifies(tmp_path: pathlib.Path) -> None:
    case_dir, _artifact = _case_with_one_artifact(tmp_path)

    summary = case_integrity_report(case_dir)["summary"]

    assert summary["modified_count"] == 0
    assert summary["custody_chain_status"] == "verified"


def test_tampering_invalidates_the_custody_verdict(tmp_path: pathlib.Path) -> None:
    case_dir, artifact = _case_with_one_artifact(tmp_path)
    artifact.write_bytes(b"tampered evidence bytes")

    report = case_integrity_report(case_dir)

    assert report["summary"]["modified_count"] == 1
    assert report["summary"]["custody_chain_status"] == "invalid"
    # The entry-hash verdict still describes the generated log, which is
    # internally consistent even when the evidence it names is not.
    assert report["custody_chain"]["verification"]["status"] == "verified"


def test_the_report_badge_follows_the_evidence(tmp_path: pathlib.Path) -> None:
    from dfs.modules.reporting.html_report import _evidence_chain

    case_dir, artifact = _case_with_one_artifact(tmp_path)
    artifact.write_bytes(b"tampered evidence bytes")
    report = case_integrity_report(case_dir)

    chain = _evidence_chain(report["artifacts"], report)

    assert chain["chain_status"] == "invalid"


def test_a_missing_artifact_is_unverified(tmp_path: pathlib.Path) -> None:
    case_dir, artifact = _case_with_one_artifact(tmp_path)
    artifact.unlink()

    summary = case_integrity_report(case_dir)["summary"]

    assert summary["missing_count"] == 1
    assert summary["custody_chain_status"] == "unverified"
