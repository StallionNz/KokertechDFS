"""Regression tests for chain-of-custody result exports."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

pytestmark = pytest.mark.gui


def _result() -> dict:
    return {
        "ok": True,
        "case_id": "CASE-825A3FFF",
        "evidence_count": 0,
        "format": "text",
        "chain_summary": {
            "chain_head_sha256": None,
            "verification": {"status": "verified"},
        },
        "signature": {"status": "not-requested"},
    }


def test_nested_chain_result_html_export_uses_custody_template(tmp_path: Path):
    from kokertechdfs.exports import export_result

    nested = {"ok": True, "data_json": json.dumps(_result())}
    outcome = export_result(nested, "html", output_dir=tmp_path)
    content = Path(outcome["output"]).read_text(encoding="utf-8")

    assert "Chain of Custody" in content
    assert "Total Findings" not in content


def test_chain_custody_html_export_uses_custody_template(tmp_path: Path):
    from kokertechdfs.exports import export_result

    outcome = export_result(_result(), "html", output_dir=tmp_path)
    content = Path(outcome["output"]).read_text(encoding="utf-8")

    assert outcome["format"] == "html"
    assert "Chain of Custody" in content
    assert "CASE-825A3FFF" in content
    assert "Declaration group closing" not in content
    assert "Total Ledger Entries" in content
    assert "Executive Security" not in content
    assert "Artifact Row Count" not in content
    assert "MASTG Reference Count" not in content
    assert "Total Findings" not in content


def test_an_exploit_result_is_not_exported_as_a_custody_exhibit(tmp_path: Path):
    """``evidence_count`` is a field any result may carry (scan F-20).

    Every exploitation result serialises one, so selecting the custody template
    on it exported an exploit run as a custody record titled "Chain of
    Custody", claiming N ledger entries and listing none.
    """
    from kokertechdfs.exports import export_result

    exploit = {
        "ok": True,
        "success": True,
        "target_id": "192.168.1.20",
        "vector_used": "usb_debugging",
        "access_level": "shell",
        "evidence_items": [{"name": "a"}, {"name": "b"}],
        "evidence_count": 2,
        "total_evidence_size": 10,
    }

    outcome = export_result(exploit, "html", output_dir=tmp_path)
    content = Path(outcome["output"]).read_text(encoding="utf-8")

    assert outcome["format"] == "html"
    # The executive report may mention custody — it renders the record's own
    # ledger status — but the custody exhibit's ledger table must not be used.
    assert "Total Findings" in content
    assert "Total Ledger Entries" not in content
    assert "Artifact Row Count" in content


def test_chain_custody_pdf_export_falls_back_without_parser_error(tmp_path: Path):
    from kokertechdfs.exports import export_result

    outcome = export_result(_result(), "pdf", output_dir=tmp_path)

    # With a PDF backend installed (xhtml2pdf ships via the `pdf` extra) the
    # export produces a real PDF; without one it degrades to HTML. Both paths
    # must succeed and stay consistent with their format marker.
    if outcome["format"] == "pdf":
        assert Path(outcome["output"]).read_bytes().startswith(b"%PDF-")
    else:
        content = Path(outcome["output"]).read_text(encoding="utf-8")
        assert "Chain of Custody" in content
        assert outcome["degraded"] is True
