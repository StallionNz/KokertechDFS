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


def test_an_unreadable_artifact_is_invalid_and_the_advisory_agrees(
    tmp_path: pathlib.Path, monkeypatch
) -> None:
    """F-1's advisory half: an ``invalid`` verdict must not be called clean.

    The advisory was chosen from ``modified_count``/``missing_count`` alone, so
    an evidence file the examiner could not read produced the ``invalid`` verdict
    beside "completed without detected artifact drift" — the same contradiction
    the verdict fix removed, one field over.
    """
    from dfs.core import _case_reporting

    case_dir, artifact = _case_with_one_artifact(tmp_path)
    real = _case_reporting.sha256_file
    resolved = artifact.resolve()

    def unreadable(path: pathlib.Path) -> tuple[str, int]:
        if pathlib.Path(path) == resolved:
            raise OSError("access denied")
        return real(path)

    monkeypatch.setattr(_case_reporting, "sha256_file", unreadable)

    report = case_integrity_report(case_dir)

    assert report["summary"]["unreadable_count"] == 1
    assert report["summary"]["custody_chain_status"] == "invalid"
    assert "without detected artifact drift" not in report["advisory"]


def test_the_integrity_report_hashes_each_artifact_once(
    tmp_path: pathlib.Path, monkeypatch
) -> None:
    """The verdict may not cost a second full read of the evidence.

    ``case_integrity_report`` builds the inventory and then the chain payload,
    and the chain used to recompute the inventory it was handed the artifacts
    for, so every artifact was hashed twice per report — on multi-GB evidence
    that is the difference between one read of the case and two. The track's
    non-functional bound is explicit: the verdict comes from the inventory that
    was already produced.
    """
    from dfs.core import _case_reporting

    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="C-1", examiner="ex", title="t")
    for index in range(3):
        artifact = case_dir / "evidence" / f"dump{index}.bin"
        artifact.write_bytes(f"evidence {index}".encode())
        register_case_artifact(
            case_dir=case_dir,
            path=artifact,
            category="evidence",
            source_command="pull",
        )

    hashed: list[str] = []
    real = _case_reporting.sha256_file

    def counting(path: pathlib.Path) -> tuple[str, int]:
        hashed.append(pathlib.Path(path).name)
        return real(path)

    monkeypatch.setattr(_case_reporting, "sha256_file", counting)

    case_integrity_report(case_dir)

    assert sorted(hashed) == ["dump0.bin", "dump1.bin", "dump2.bin"]


def test_a_missing_artifact_is_unverified(tmp_path: pathlib.Path) -> None:
    case_dir, artifact = _case_with_one_artifact(tmp_path)
    artifact.unlink()

    summary = case_integrity_report(case_dir)["summary"]

    assert summary["missing_count"] == 1
    assert summary["custody_chain_status"] == "unverified"
