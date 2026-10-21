"""Every surface that reports a case's integrity must report the record verdict.

The core computes ``case_record_status`` — the verdict that folds the store's event
chain into the artifact verdict — and it used to reach nothing: the export adapter
substituted ``verified`` for a missing verification, the comparison table had no row
for it, and the evidence-chain payload carried only the custody verdict. A broken
audit trail therefore rendered beside a green custody badge (scan F-2, F-5).
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from dfs.core._case_reporting import case_integrity_report
from dfs.core._case_store import STORE_FILENAME
from dfs.core.case import create_case_workspace, register_case_artifact
from dfs.modules.reporting.context import _comparison_integrity_rows
from dfs.modules.reporting.html_report import _evidence_chain
from kokertechdfs.exports import _chain_report_context


def _case_with_artifact(tmp_path: Path) -> Path:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-SURFACES", examiner="Examiner", title="Surfaces"
    )
    artifact = case_dir / "evidence" / "capture.bin"
    artifact.write_bytes(b"evidence")
    register_case_artifact(
        case_dir=case_dir, path=artifact, category="forensics-dump", source_command="demo"
    )
    return case_dir


def _break_the_trail(case_dir: Path) -> None:
    with closing(sqlite3.connect(case_dir / STORE_FILENAME)) as conn, conn:
        conn.execute("DELETE FROM events WHERE event_id = (SELECT MIN(event_id) FROM events)")


def test_a_missing_verification_is_never_exported_as_verified() -> None:
    context = _chain_report_context({"case_id": "CASE-1", "evidence_count": 2, "entries": []})

    assert context["verification"] == {"status": "unknown"}


def test_an_exported_verification_is_propagated_unchanged() -> None:
    context = _chain_report_context(
        {
            "case_id": "CASE-1",
            "chain_summary": {"verification": {"status": "invalid", "reason": "edited"}},
        }
    )

    assert context["verification"] == {"status": "invalid", "reason": "edited"}


def test_the_comparison_table_has_a_case_record_row() -> None:
    left = {"integrity": {"summary": {"case_record_status": "verified"}}}
    right = {"integrity": {"summary": {"case_record_status": "invalid"}}}

    rows = _comparison_integrity_rows(left, right)

    record = next(row for row in rows if row["key"] == "case_record_status")
    assert record["label"] == "Case record"
    assert record["status"] == "changed"
    assert record["left"] == "verified"
    assert record["right"] == "invalid"


def test_the_evidence_chain_payload_carries_the_record_verdict(tmp_path: Path) -> None:
    case_dir = _case_with_artifact(tmp_path)
    _break_the_trail(case_dir)

    report = case_integrity_report(case_dir)
    payload = _evidence_chain(report["artifacts"], report)

    assert payload["empty"] is False
    assert payload["chain_status"] == "verified"
    assert payload["record_status"] == "invalid"


def test_the_empty_chain_payload_claims_no_record_verdict() -> None:
    payload = _evidence_chain([], None)

    assert payload["record_status"] == "unknown"
