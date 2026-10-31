"""Every surface that reports a case's integrity must report the record verdict.

The core computes ``case_record_status`` — the verdict that folds the store's event
chain into the artifact verdict — and it used to reach nothing: the export adapter
substituted ``verified`` for a missing verification, the comparison table had no row
for it, and the evidence-chain payload carried only the custody verdict. A broken
audit trail therefore rendered beside a green custody badge (scan F-2, F-5).
"""

from __future__ import annotations

import pathlib
import sqlite3
from contextlib import closing
from pathlib import Path

from dfs.core._case_reporting import case_integrity_report
from dfs.core._case_store import STORE_FILENAME
from dfs.core.case import create_case_workspace, register_case_artifact
from dfs.modules.reporting.context import _comparison_integrity_rows
from dfs.modules.reporting.html_report import _evidence_chain, render_html_report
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


def _technical_html(integrity: dict | None) -> str:
    template = (
        pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates" / "technical_report.html"
    )
    return render_html_report(
        template,
        {
            "case_id": "CASE-SEAL",
            "report_metrics": {},
            "artifacts": [],
            "evidence_inventory": [],
            "integrity": integrity,
        },
    )


def test_the_technical_seal_names_the_artifact_hashes(tmp_path: Path) -> None:
    """The seal verifies bytes, so its heading may only claim that.

    The headings read "Forensic Cryptographic Integrity Verified" / "Evidence
    Verification Warning", which an examiner reads as a verdict on the case — and
    once the record badge lands inside the same seal, a report can carry
    `Case record: invalid` under a line announcing forensic integrity. The seal's
    subject is the manifest's hashes; the case-level verdicts are the badges.
    """
    case_dir = _case_with_artifact(tmp_path)
    _break_the_trail(case_dir)

    html = _technical_html(case_integrity_report(case_dir))

    assert "Artifact Hashes Verified" in html
    assert "Forensic Cryptographic Integrity Verified" not in html
    assert "Case record: invalid" in html


def test_a_modified_artifact_is_a_hash_mismatch_not_a_case_verdict(tmp_path: Path) -> None:
    case_dir = _case_with_artifact(tmp_path)
    (case_dir / "evidence" / "capture.bin").write_bytes(b"changed after registration")

    html = _technical_html(case_integrity_report(case_dir))

    assert "Artifact Hash Mismatch" in html
    assert "Forensic Cryptographic Integrity Verified" not in html
    assert "Evidence Verification Warning" not in html


def test_an_empty_inventory_claims_no_hash_verification() -> None:
    html = _technical_html({"summary": {"artifact_count": 0}})

    assert "No Artifact Hashes to Verify" in html
    assert "Artifact Hashes Verified" not in html
    assert "Dfs verified all hashes on files." not in html


def test_a_report_without_an_integrity_block_claims_no_verification() -> None:
    html = _technical_html(None)

    assert "Artifact Hashes Not Verified" in html
    assert "Artifact Hashes Verified" not in html
    assert "Dfs verified all hashes on files." not in html


def test_the_technical_report_carries_both_verdicts(tmp_path: Path) -> None:
    """The default report template is a surface too.

    The executive report gained a second badge for the record verdict; the technical
    template — what `dfs report generate` writes by default and what the GUI exports
    for an action result — kept a seal reading "Forensic Cryptographic Integrity
    Verified" with no custody or record verdict anywhere, so a broken audit trail
    reached the reader only as an advisory note.
    """
    case_dir = _case_with_artifact(tmp_path)
    _break_the_trail(case_dir)
    report = case_integrity_report(case_dir)
    template = (
        pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates" / "technical_report.html"
    )

    html = render_html_report(
        template,
        {
            "case_id": "CASE-SURFACES",
            "report_metrics": {},
            "artifacts": [],
            "evidence_inventory": [],
            "integrity": report,
        },
    )

    assert "Chain of custody: verified" in html
    assert "Case record: invalid" in html
    assert 'class="badge critical">Case record: invalid' in html


def test_the_technical_seal_keeps_the_shield_when_the_hashes_matched(tmp_path: Path) -> None:
    case_dir = _case_with_artifact(tmp_path)

    html = _technical_html(case_integrity_report(case_dir))

    assert "🛡️" in html
    assert "integrity-seal muted" not in html


def test_the_technical_seal_shows_no_shield_when_nothing_was_hashed() -> None:
    """The pictogram is a claim too, so it has to follow the heading.

    With the heading narrowed to "No Artifact Hashes to Verify", the shield beside
    it still read as protection over an inventory that holds nothing.
    """
    html = _technical_html({"summary": {"artifact_count": 0}})

    assert "🛡️" not in html
    assert '<div class="seal-icon">➖</div>' in html
    assert "integrity-seal muted" in html


def test_the_technical_seal_shows_no_shield_without_an_integrity_report() -> None:
    html = _technical_html(None)

    assert "🛡️" not in html
    assert '<div class="seal-icon">❔</div>' in html
    assert "integrity-seal muted" in html


def _executive_html(integrity: dict | None, inventory: list[dict] | None = None) -> str:
    template = (
        pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates" / "executive_report.html"
    )
    return render_html_report(
        template,
        {
            "case_id": "CASE-SEAL",
            "report_metrics": {},
            "artifacts": [],
            "evidence_inventory": inventory or [],
            "integrity": integrity,
        },
    )


def test_the_executive_seal_names_the_custody_chain(tmp_path: Path) -> None:
    """The seal renders the custody verdict, so its heading may only claim that.

    "Forensic Chain Integrity Verified" read as a verdict on the whole case while
    the chain tab beside it can print `Case record: invalid`.
    """
    case_dir = _case_with_artifact(tmp_path)
    _break_the_trail(case_dir)

    html = _executive_html(
        case_integrity_report(case_dir),
        inventory=[{"artifact_id": "art-1", "path": "evidence/capture.bin"}],
    )

    assert "Chain of Custody Verified" in html
    assert "Forensic Chain Integrity Verified" not in html
    # The case-level verdict keeps its own badge; the heading no longer overrides it.
    assert "Case record: invalid" in html


def test_a_modified_artifact_is_an_invalid_chain_not_a_case_verdict(tmp_path: Path) -> None:
    case_dir = _case_with_artifact(tmp_path)
    (case_dir / "evidence" / "capture.bin").write_bytes(b"changed after registration")

    html = _executive_html(case_integrity_report(case_dir))

    assert "Chain of Custody Invalid" in html
    assert "Chain of Custody Verified" not in html
    assert "Forensic Evidence Tampered / Incomplete" not in html


def test_a_missing_artifact_is_an_unverified_chain(tmp_path: Path) -> None:
    case_dir = _case_with_artifact(tmp_path)
    (case_dir / "evidence" / "capture.bin").unlink()

    html = _executive_html(case_integrity_report(case_dir))

    assert "Chain of Custody Unverified" in html
    assert "Chain of Custody Verified" not in html


def test_an_empty_inventory_claims_no_custody_verification() -> None:
    html = _executive_html({"summary": {"artifact_count": 0, "custody_chain_status": "empty"}})

    assert "No Chain of Custody to Verify" in html
    assert "Chain of Custody Verified" not in html
    assert "ALL CLEAR" not in html


def test_a_report_without_an_integrity_block_claims_no_custody_verdict() -> None:
    html = _executive_html(None)

    assert "Chain of Custody Not Verified" in html
    assert "Chain of Custody Verified" not in html
    assert "ALL CLEAR" not in html


def test_the_executive_seal_carries_the_record_verdict_without_an_evidence_chain(
    tmp_path: Path,
) -> None:
    """SPEC-9: an empty case still says whether its record verifies.

    The evidence-chain tab renders `Case record:` only for a non-empty chain, so
    a case with no artifacts whose audit trail was edited showed no record
    verdict anywhere in the executive report.

    Deleting the only event leaves an empty trail, which the store reports as
    ``unavailable`` — not ``invalid``: nothing was read that disagreed, the
    trail simply is not there (see ``test_case_event_chain``). The seal must
    therefore carry whichever verdict the core computed, never a silent pass.
    """
    case_dir = tmp_path / "empty-case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-EMPTY", examiner="Examiner", title="Empty"
    )
    _break_the_trail(case_dir)

    report = case_integrity_report(case_dir)
    verdict = report["summary"]["case_record_status"]
    assert verdict == "unverified"
    assert verdict != "verified"

    html = _executive_html(report)

    assert "No Chain of Custody to Verify" in html
    assert f"Case record: {verdict}" in html
    assert f'class="badge critical">Case record: {verdict}' in html


def test_the_tui_integrity_text_carries_every_verdict_the_cli_prints(tmp_path: Path) -> None:
    """The TUI's copy stopped at three verdicts; a broken trail read as clean there."""
    from dfs_headless_cli._tui_callback_helpers import _render_integrity_text

    case_dir = _case_with_artifact(tmp_path)
    _break_the_trail(case_dir)

    text = _render_integrity_text(case_integrity_report(case_dir))

    assert "- External (outside the case):" in text
    assert "- Audit trail: invalid" in text
    assert "- Case record: invalid" in text


def test_both_surfaces_print_the_same_integrity_text(tmp_path: Path) -> None:
    """One renderer: two copies of this text is how the TUI fell behind."""
    from dfs_headless_cli._tui_callback_helpers import _render_integrity_text as tui_text
    from dfs_headless_cli.report import _render_integrity_text as cli_text

    case_dir = _case_with_artifact(tmp_path)
    report = case_integrity_report(case_dir)

    assert tui_text(report) == cli_text(report)


def test_an_integrity_payload_missing_a_key_still_renders() -> None:
    """Direct indexing raised KeyError instead of printing what it had."""
    from dfs_headless_cli._tui_callback_helpers import _render_integrity_text

    text = _render_integrity_text(
        {
            "case_id": "CASE-1",
            "examiner": "Examiner",
            "verified_at_utc": "2026-01-01T00:00:00Z",
            "summary": {"artifact_count": 1},
        }
    )

    assert "- Verified: 0" in text
    assert "- Case record: unknown" in text
    assert "Advisory:" in text
