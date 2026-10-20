"""Regression coverage for case-backed report export payloads."""

from __future__ import annotations

import json
from pathlib import Path

from dfs.core.case import create_case_workspace
from dfs.modules.reporting.context import build_report_context
from dfs.modules.reporting.html_report import render_html_report


def test_manifest_shaped_payload_renders_without_parser_error(tmp_path: Path) -> None:
    case_dir = tmp_path / "CASE-1BF17FDF"
    create_case_workspace(
        case_dir=case_dir,
        case_id="CASE-1BF17FDF",
        examiner="JDK Builders",
        title="KokertechDFS Investigation",
    )
    manifest = json.loads((case_dir / "case_manifest.json").read_text(encoding="utf-8"))
    payload = {
        "ok": True,
        "data": manifest,
        "data_json": json.dumps(manifest),
    }

    context = build_report_context(
        case_id=manifest["case_id"],
        artifacts=payload["data"].get("artifacts", []),
        case_dir=case_dir,
        generated_at="2026-09-02 00:00:00 +0000",
    )
    from kokertechdfs.exports import _default_template_root

    template = _default_template_root() / "executive_report.html"

    html = render_html_report(template, context)

    assert "CASE-1BF17FDF" in html
    assert "Declaration group closing" not in html
    assert "CASE-1BF17FDF" in html
