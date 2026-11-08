import pathlib

from dfs.core.case import create_case_workspace, register_case_artifact
from dfs.modules.reporting.context import build_comparison_context, build_report_context
from dfs.modules.reporting.html_report import (
    _artifact_preview_rows,
    _evidence_chain,
    _prepare_context,
    render_html_report,
    write_html_report,
)


def test_render_context_metrics(tmp_path: pathlib.Path) -> None:
    """Verify report context produces consistent metric keys."""
    context = build_report_context(
        case_id=None, artifacts=[{"id": "a", "title": "x"}], case_dir=None
    )
    assert context["report_metrics"]["artifact_row_count"] == 1
    assert context["report_metrics"]["total_findings"] == 1
    assert context["report_metrics"]["evidence_item_count"] == 0
    assert context["artifacts"] == [{"id": "a", "title": "x"}]


def test_render_html_report(tmp_path: pathlib.Path) -> None:
    tpl = tmp_path / "t.html"
    tpl.write_text("<h1>{{ case_id }}</h1>", encoding="utf-8")
    html = render_html_report(tpl, {"case_id": "X"})
    assert "<h1>X</h1>" in html


def test_render_builtin_report_templates(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-HTML", examiner="Examiner", title="Phase 2 Report"
    )
    evidence = case_dir / "evidence" / "sample.json"
    evidence.write_text('{"package": "com.example.app", "score": 9}', encoding="utf-8")
    register_case_artifact(
        case_dir=case_dir, path=evidence, category="apk-analyze", source_command="apk analyze"
    )

    context = build_report_context(
        case_id=None, artifacts=[{"name": "apk", "count": 1}], case_dir=case_dir
    )
    template_root = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"

    executive = render_html_report(template_root / "executive.html", context)
    technical = render_html_report(template_root / "technical.html", context)

    assert "CASE-HTML" in executive
    assert "Phase 2 Report" in executive
    assert "report payload includes 1 top-level artifact row" in executive.lower()
    assert "from action result payload" in executive
    assert "artifact-0001" in executive
    assert "apk-analyze" in executive
    assert context["artifact_preview_rows"] == context["evidence_inventory"][:25]
    assert "<th>Category / Title</th>" in executive
    assert "apk-analyze" in executive
    assert "APK analysis output (manifest, permissions, risk, or decompile)." in executive
    assert "evidence\\sample.json" in executive or "evidence/sample.json" in executive

    assert "verified" in executive.lower()
    assert "sample.json" in executive
    assert context["case_summary"]["created_at_utc"]
    assert context["case_summary"]["updated_at_utc"]
    assert context["case_summary"]["created_at_utc"][:19] in executive
    assert context["case_summary"]["updated_at_utc"][:19] in executive
    assert "operator guidance" in technical.lower()
    assert "template_readiness" in technical


def test_executive_report_renders_artifact_descriptions() -> None:
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-DESC-REPORT",
            "report_metrics": {},
            "artifacts": [],
            "evidence_inventory": [
                {
                    "artifact_id": "artifact-0001",
                    "category": "report-html",
                    "status": "verified",
                    "path": "reports/technical_CASE-DESC-REPORT.html",
                    "description": "Technical report for CASE-DESC-REPORT (HTML).",
                }
            ],
            "artifact_preview_rows": [
                {
                    "artifact_id": "artifact-0001",
                    "category": "report-html",
                    "status": "verified",
                    "path": "reports/technical_CASE-DESC-REPORT.html",
                    "description": "Technical report for CASE-DESC-REPORT (HTML).",
                }
            ],
        },
    )

    # Description renders in both the Evidence Inventory and Artifact Preview.
    assert "Technical report for CASE-DESC-REPORT (HTML)." in html
    assert 'class="artifact-desc"' in html
    assert html.count('class="artifact-desc"') >= 2


def test_executive_artifact_preview_uses_evidence_fields() -> None:
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-EVIDENCE",
            "report_metrics": {},
            "artifacts": [
                {
                    "artifact_id": "artifact-0001",
                    "category": "report-html",
                    "status": "verified",
                    "path": r"reports\\technical_CASE-EVIDENCE.html",
                }
            ],
            "evidence_inventory": [
                {
                    "artifact_id": "artifact-0001",
                    "category": "report-html",
                    "status": "verified",
                    "path": r"reports\\technical_CASE-EVIDENCE.html",
                }
            ],
        },
    )

    assert "artifact-0001" in html
    assert "report-html" in html
    assert "verified" in html.lower()
    assert "reports\\\\technical_CASE-EVIDENCE.html" in html
    assert "<th>Artifact ID</th>" in html
    assert "<th>Category / Title</th>" in html
    assert "<td>report-html</td>" in html
    assert 'href="#artifact-detail-artifact-0001"' in html
    assert 'id="artifact-detail-artifact-0001"' in html
    assert "Jump to details for artifact-0001" in html
    assert "badge low" in html
    assert "verified" in html.lower()


def test_executive_report_artifact_tables_have_search_filters() -> None:
    """Artifact tables render client-side filter controls with live counts."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-FILTER",
            "report_metrics": {},
            "artifacts": [],
            "evidence_inventory": [
                {
                    "artifact_id": "artifact-0001",
                    "category": "sms-extract",
                    "status": "verified",
                    "path": "evidence/sms.json",
                    "detail_anchor": "artifact-detail-artifact-0001",
                },
                {
                    "artifact_id": "artifact-0002",
                    "category": "apk-analyze",
                    "status": "modified",
                    "path": "evidence/app.apk",
                    "detail_anchor": "artifact-detail-artifact-0002",
                },
            ],
            "artifact_preview_rows": [
                {
                    "artifact_id": "artifact-0001",
                    "category": "sms-extract",
                    "status": "verified",
                    "path": "evidence/sms.json",
                    "detail_anchor": "artifact-detail-artifact-0001",
                }
            ],
        },
    )

    # Filter inputs are wired to their tables by ID.
    assert 'data-filter-table="evidence-inventory-table"' in html
    assert 'data-filter-table="artifact-preview-table"' in html
    assert 'id="evidence-inventory-table"' in html
    assert 'id="artifact-preview-table"' in html
    assert 'aria-label="Filter evidence inventory rows"' in html
    assert 'aria-label="Filter artifact preview rows"' in html

    # Live row counts and no-match empty states exist.
    assert 'class="filter-count"' in html
    assert "2 rows" in html
    assert 'aria-live="polite"' in html
    assert 'class="filter-empty muted" hidden' in html
    assert "No evidence rows match this filter." in html
    assert "No preview rows match this filter." in html

    # Filtering logic ships with the report and is print-safe.
    assert "function initTableFilters()" in html
    assert "initTableFilters();" in html
    assert ".table-filter-bar { display: none !important; }" in html
    assert "tr[hidden] { display: none !important; }" in html


def test_executive_report_sha256_verification_badges() -> None:
    """Evidence rows show per-artifact SHA-256 verification badges and tooltips."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    recorded = "a" * 64
    current = "b" * 64
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-SHA",
            "report_metrics": {},
            "artifacts": [],
            "evidence_inventory": [
                {
                    "artifact_id": "artifact-0001",
                    "category": "sms-extract",
                    "status": "verified",
                    "recorded_sha256": recorded,
                    "current_sha256": recorded,
                    "path": "evidence/sms.json",
                    "detail_anchor": "artifact-detail-artifact-0001",
                },
                {
                    "artifact_id": "artifact-0002",
                    "category": "apk-analyze",
                    "status": "modified",
                    "recorded_sha256": recorded,
                    "current_sha256": current,
                    "path": "evidence/app.apk",
                    "detail_anchor": "artifact-detail-artifact-0002",
                },
                {
                    "artifact_id": "artifact-0003",
                    "category": "timeline",
                    "status": "missing",
                    "recorded_sha256": recorded,
                    "current_sha256": None,
                    "path": "evidence/gone.json",
                    "detail_anchor": "artifact-detail-artifact-0003",
                },
            ],
        },
    )

    # Verification and SHA-256 columns exist.
    assert "<th>Verification</th>" in html
    assert "<th>SHA-256</th>" in html

    # Verified row: green badge, truncated hash, match tooltip.
    assert (
        '<span class="badge low" title="SHA-256 matches the hash recorded at registration.">verified</span>'
        in html
    )
    assert (
        f'<code class="sha256-cell" title="SHA-256 matches the hash recorded at registration.">{recorded[:12]}…</code>'
        in html
    )

    # Modified row: high-risk badge with recorded-vs-current tooltip.
    assert (
        '<span class="badge high" title="SHA-256 differs from the hash recorded at registration.'
        in html
    )
    assert f"Recorded {recorded[:16]}… vs current {current[:16]}…" in html

    # Missing row: critical badge.
    assert (
        '<span class="badge critical" title="File is absent from the case workspace.">missing</span>'
        in html
    )

    # Truncated digests render (12 chars + ellipsis).
    assert f"{recorded[:12]}…" in html
    assert f"{current[:12]}…" in html

    # Badge classes ship through the CSS.
    assert ".sha256-cell" in html


def test_executive_report_severity_donut_chart() -> None:
    """Overview renders an SVG severity donut with legend and empty state."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    findings = [
        {"id": "f1", "title": "A", "severity": "critical"},
        {"id": "f2", "title": "B", "severity": "critical"},
        {"id": "f3", "title": "C", "severity": "high"},
        {"id": "f4", "title": "D", "severity": "medium"},
        {"id": "f5", "title": "E", "severity": "low"},
        {"id": "f6", "title": "F", "severity": "info"},
    ]
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-DONUT",
            "report_metrics": {},
            "artifacts": findings,
            "evidence_inventory": [],
        },
    )

    assert 'id="severity-distribution-card"' in html
    assert 'class="donut-chart"' in html
    assert (
        'aria-label="Findings severity distribution: critical: 2 (33.3%), high: 1 (16.7%), medium: 1 (16.7%), low: 1 (16.7%), info: 1 (16.7%)"'
        in html
    )

    # One SVG segment per present severity, in fixed order, badge-matched colors.
    assert html.count('class="donut-segment"') == 5
    assert 'stroke="#dc2626"' in html  # critical
    assert 'stroke="#ef4444"' in html  # high
    assert 'stroke="#f59e0b"' in html  # medium
    assert 'stroke="#10b981"' in html  # low
    assert 'stroke="#6366f1"' in html  # info

    # Segment geometry: dasharray/dashoffset precomputed, chart rotated from 12 o'clock.
    assert "stroke-dasharray=" in html
    assert "stroke-dashoffset=" in html
    assert 'transform="rotate(-90 80 80)"' in html

    # Center total and legend with counts and percentages.
    assert ">6</text>" in html
    assert ">findings</text>" in html
    assert 'aria-label="Severity legend"' in html
    assert "2 · 33.3%" in html
    assert "1 · 16.7%" in html
    assert '<span class="badge critical">critical</span>' in html

    # Hover titles per segment.
    assert "<title>critical: 2 (33.3%)</title>" in html


def test_executive_report_severity_donut_empty_state() -> None:
    """Reports with no findings show the donut empty state, not a blank chart."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-DONUT-EMPTY",
            "report_metrics": {},
            "artifacts": [],
            "evidence_inventory": [],
        },
    )

    assert 'id="severity-distribution-card"' in html
    assert "No findings registered in this report context." in html
    assert 'class="donut-chart"' not in html


def test_executive_report_category_bar_chart() -> None:
    """Overview renders a horizontal category breakdown with counts and percentages."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    inventory = [
        {"artifact_id": "a1", "category": "sms-extract", "status": "verified"},
        {"artifact_id": "a2", "category": "sms-extract", "status": "verified"},
        {"artifact_id": "a3", "category": "sms-extract", "status": "verified"},
        {"artifact_id": "a4", "category": "apk-analyze", "status": "modified"},
        {"artifact_id": "a5", "category": "apk-analyze", "status": "verified"},
        {"artifact_id": "a6", "category": "timeline", "status": "missing"},
    ]
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-BARS",
            "report_metrics": {},
            "artifacts": [],
            "evidence_inventory": inventory,
        },
    )

    assert 'id="category-breakdown-card"' in html
    assert "Evidence by Category" in html

    # Inventory is the preferred source: sms-extract 3, apk-analyze 2, timeline 1.
    assert (
        'aria-label="Evidence distribution by category: sms-extract: 3 (50.0%), apk-analyze: 2 (33.3%), timeline: 1 (16.7%)"'
        in html
    )

    # Bars render with precomputed widths, per-category colors, and counts.
    assert html.count('class="category-bar-fill"') == 3
    assert 'style="width: 50.0%;' in html
    assert 'style="width: 33.3%;' in html
    assert 'style="width: 16.7%;' in html
    assert "3 · 50.0%" in html
    assert "2 · 33.3%" in html
    assert "1 · 16.7%" in html

    # Summary line and category name cells.
    assert "6 evidence item(s) across 3 categories." in html
    assert 'class="category-bar-name"' in html


def test_executive_report_category_bar_falls_back_to_findings() -> None:
    """Standalone reports without inventory chart finding categories."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-BARS-FINDINGS",
            "report_metrics": {},
            "artifacts": [
                {"id": "f1", "title": "A", "severity": "high", "category": "frida-hook"},
                {"id": "f2", "title": "B", "severity": "low", "category": "frida-hook"},
            ],
            "evidence_inventory": [],
        },
    )

    assert "frida-hook: 2 (100.0%)" in html
    assert "2 evidence item(s) across 1 categories." in html


def test_executive_report_category_bar_empty_state() -> None:
    """Reports with no categorized data show the bar chart empty state."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-BARS-EMPTY",
            "report_metrics": {},
            "artifacts": [],
            "evidence_inventory": [],
        },
    )

    assert 'id="category-breakdown-card"' in html
    assert "No categorized evidence registered in this report context." in html
    assert 'class="category-bars"' not in html


def test_executive_report_footer_version_and_content_hash() -> None:
    """Footer shows report version and a deterministic SHA-256 content hash."""
    import hashlib
    import json as jsonlib

    from dfs import __version__

    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    inventory = [
        {
            "artifact_id": "artifact-0001",
            "category": "sms-extract",
            "status": "verified",
            "path": "evidence/sms.json",
        }
    ]
    context = {
        "case_id": "CASE-STAMP",
        "generated_at": "2026-09-05 12:00:00",
        "report_metrics": {},
        "artifacts": [],
        "evidence_inventory": inventory,
        "integrity": {"summary": {"verified_count": 1}},
    }
    html = render_html_report(base / "executive_report.html", context)

    # The digest covers the conclusions too, not just the inputs to them (scan
    # F-2): sections, highlights, timeline, recommendations and the job /
    # runtime outcomes are all part of the payload. Here each is empty or
    # derived-empty, so the expectation stays readable.
    expected_payload = {
        "case_id": "CASE-STAMP",
        "artifacts": [],
        "evidence_inventory": inventory,
        "integrity": {"summary": {"verified_count": 1}, "advisory": None},
        "report_sections": [],
        "highlights": [],
        "collection_timeline": [],
        "collection_timeline_by_device": [],
        "recommendations": [],
        "job_outcomes": {},
        "runtime_sessions": {},
    }
    expected_hash = hashlib.sha256(
        jsonlib.dumps(expected_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    assert 'id="report-footer"' in html
    assert 'class="report-stamp"' in html
    assert f"Report version <code>{__version__}</code>" in html
    assert f'<code id="report-content-hash">{expected_hash[:16]}…</code>' in html
    assert "Generated 2026-09-05 12:00:00" in html

    # The hash is deterministic: same payload, same hash on re-render.
    html_again = render_html_report(base / "executive_report.html", context)
    assert f"{expected_hash[:16]}" in html_again

    # The full digest is embedded in the hover title for auditing.
    assert expected_hash not in html  # only the short form renders in code


def test_content_hash_covers_the_reports_conclusions() -> None:
    """Two reports differing only in their conclusions must not share a fingerprint.

    The stamp used to hash only case id, artifacts, inventory and the integrity
    summary (scan F-2), while its docstring promised a fingerprint over the
    report's evidence-bearing data. Sections, timeline, job outcomes and
    recommendations could be rewritten without changing the published hash, so
    the hash vouched for a report it had never read.
    """
    base = {"case_id": "CASE-CONCLUSIONS", "artifacts": [], "evidence_inventory": []}
    clean = _prepare_context(
        {
            **base,
            "report_sections": [
                {"title": "Exfiltration", "summary": "No outbound traffic found.", "status": "low"}
            ],
        }
    )
    alarming = _prepare_context(
        {
            **base,
            "report_sections": [
                {
                    "title": "Exfiltration",
                    "summary": "Captured traffic to a known exfiltration host.",
                    "status": "critical",
                }
            ],
        }
    )

    assert clean["report_content_hash"] != alarming["report_content_hash"]


def test_content_hash_covers_a_mapping_shaped_artifact_payload() -> None:
    """A context whose ``artifacts`` is a mapping must still be fingerprinted.

    ``_digest_rows`` used to return ``[]`` for anything that was not a list, so
    two reports carrying different artifact mappings produced the same content
    hash while the stamp claimed to cover artifacts. The public writers take an
    arbitrary context, so the digest has to cover whatever shape it is given.
    """
    first = _prepare_context(
        {"case_id": "C", "artifacts": {"rows": [{"id": 1}]}, "report_metrics": {}}
    )
    second = _prepare_context(
        {"case_id": "C", "artifacts": {"rows": [{"id": 2}]}, "report_metrics": {}}
    )

    assert first["report_content_hash"] != second["report_content_hash"]


def test_executive_report_content_hash_changes_with_payload() -> None:
    """Modifying evidence payload changes the rendered content hash."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"

    def render(inventory: list[dict[str, object]]) -> str:
        return render_html_report(
            base / "executive_report.html",
            {
                "case_id": "CASE-DRIFT",
                "report_metrics": {},
                "artifacts": [],
                "evidence_inventory": inventory,
            },
        )

    first = render([{"artifact_id": "a1", "category": "x", "status": "verified"}])
    second = render([{"artifact_id": "a1", "category": "x", "status": "modified"}])

    def stamped(document: str) -> str:
        marker = 'id="report-content-hash">'
        start = document.index(marker) + len(marker)
        return document[start : document.index("…</code>", start)]

    assert stamped(first) != stamped(second)


def test_executive_report_interactions_are_rendered_as_executable_controls() -> None:
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-EXPORT",
            "case_title": "Export Test",
            "generated_at": "now",
            "artifacts": [],
            "evidence_inventory": [],
            "integrity": {},
            "report_metrics": {},
        },
    )

    assert "onclick=\"switchTab('case')\"" in html
    assert "function switchTab(tabId)" in html
    assert "function toggleTheme()" in html
    assert "window.print();" in html
    assert "const REPORT_EXPORT_DATA =" in html
    assert "const REPORT_EXPORT_FILENAME =" in html
    assert "application/json" in html
    assert "link.download = REPORT_EXPORT_FILENAME" in html
    assert 'onclick="copyReportJson()"' in html
    assert "Copy as JSON" in html
    assert "function copyReportJson()" in html
    assert "navigator.clipboard && navigator.clipboard.writeText" in html
    assert "document.execCommand('copy')" in html
    assert "JSON report copied to clipboard." in html
    assert "For now, download as JSON" not in html
    assert "_report.json'" not in html
    assert "@media print" in html
    assert ".tab-content + .tab-content" in html


def test_tojson_pretty_handles_missing_optional_values(tmp_path: pathlib.Path) -> None:
    template = tmp_path / "report.html"
    template.write_text("<pre>{{ payload | tojson_pretty }}</pre>", encoding="utf-8")

    from jinja2.runtime import Undefined

    html = render_html_report(
        template,
        {"payload": {"details": {"optional": Undefined(name="optional")}}},
    )

    assert "&#34;optional&#34;: null" in html


def test_executive_report_handles_missing_optional_export_values() -> None:
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    from jinja2.runtime import Undefined

    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-MISSING",
            "report_metrics": {},
            "report_export_data": {"optional": Undefined(name="optional")},
        },
    )

    assert 'const REPORT_EXPORT_DATA = {"optional": null};' in html


def test_executive_report_export_data_is_json_safe() -> None:
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-QUOTE",
            "case_title": "Title with 'quotes' and </script>",
            "generated_at": "now",
            "artifacts": [{"details": "line 1\\nline 2"}],
            "evidence_inventory": [],
            "integrity": {},
            "report_metrics": {},
        },
    )

    assert "const REPORT_EXPORT_DATA =" in html
    export_block = html.split("const REPORT_EXPORT_DATA =", 1)[1].split(
        "const REPORT_EXPORT_FILENAME", 1
    )[0]
    assert "</script>" not in export_block
    assert "Title with" in html


def test_metric_sub_label_filter(tmp_path: pathlib.Path) -> None:
    from dfs.modules.reporting.html_report import _metric_sub_label

    assert _metric_sub_label("artifact_row_count") == "from action result payload"
    assert _metric_sub_label("total_findings") == "total artifacts reported"
    assert _metric_sub_label("unknown_metric") == ""


def test_metric_sub_labels_reach_the_rendered_report() -> None:
    """The sub-label table must be visible to the template, not just to tests.

    The helper unit test above passed for months while the report rendered
    ``_METRIC_LABELS`` in the metric-sub span and ``_METRIC_SUB_LABELS`` was
    never exposed to Jinja at all.
    """
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-METRIC-SUB",
            "report_metrics": {"artifact_row_count": 3},
            "artifacts": [],
        },
    )

    assert "from action result payload" in html
    assert 'class="metric-sub"' in html


def test_write_html_report_alias_resolution_and_normalized_artifacts(
    tmp_path: pathlib.Path,
) -> None:
    alias_dir = tmp_path / "templates"
    alias_dir.mkdir()
    (alias_dir / "executive_report.html").write_text(
        "<p>{{ artifacts | length }}</p>", encoding="utf-8"
    )

    output = tmp_path / "out.html"
    write_html_report(
        alias_dir / "executive.html", {"artifacts": [{"id": "a"}, {"id": "b"}]}, output
    )

    assert output.read_text(encoding="utf-8") == "<p>2</p>"


def test_write_html_report_scalar_artifact(tmp_path: pathlib.Path) -> None:
    alias_dir = tmp_path / "templates"
    alias_dir.mkdir()
    (alias_dir / "executive_report.html").write_text(
        "<p>{{ artifacts | length }}</p>", encoding="utf-8"
    )

    output = tmp_path / "out.html"
    ctx = build_report_context(
        case_id=None,
        artifacts=[{"id": "finding-1", "title": "Test", "severity": "high", "details": {"x": 1}}],
        case_dir=None,
    )
    write_html_report(alias_dir / "executive.html", ctx, output)

    assert output.read_text(encoding="utf-8") == "<p>1</p>"


def test_write_html_report_empty_artifacts(tmp_path: pathlib.Path) -> None:
    alias_dir = tmp_path / "templates"
    alias_dir.mkdir()
    (alias_dir / "executive_report.html").write_text(
        "<p>{{ artifacts | length }}</p>", encoding="utf-8"
    )

    output = tmp_path / "out.html"
    write_html_report(alias_dir / "executive.html", {"artifacts": []}, output)

    assert output.read_text(encoding="utf-8") == "<p>0</p>"


def test_write_html_report_normalized_single_dict(tmp_path: pathlib.Path) -> None:
    alias_dir = tmp_path / "templates"
    alias_dir.mkdir()
    (alias_dir / "executive_report.html").write_text(
        "<p>{{ artifacts | length }} artifacts</p>", encoding="utf-8"
    )

    output = tmp_path / "out.html"
    ctx = build_report_context(
        case_id=None,
        artifacts={"id": "single", "title": "One", "severity": "high"},
        case_dir=None,
    )
    write_html_report(alias_dir / "executive.html", ctx, output)

    assert output.read_text(encoding="utf-8") == "<p>1 artifacts</p>"


def test_executive_report_recommendations_render_with_anchors() -> None:
    """Overview renders prioritized recommendations with working finding links."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-RECS",
            "report_metrics": {},
            "artifacts": [
                {"id": "f1", "title": "A", "severity": "critical"},
                {"id": "f2", "title": "B", "severity": "high"},
                {"id": "f3", "title": "C", "severity": "medium"},
            ],
            "evidence_inventory": [],
            "integrity": {"summary": {"modified_count": 1, "missing_count": 2}},
        },
    )

    assert 'id="recommendations-card"' in html
    assert "Prioritized Next-Step Recommendations" in html

    # Ordered by priority: critical, high (twice: severity + integrity), medium.
    assert '<span class="badge critical">critical</span>' in html
    assert '<span class="badge high">high</span>' in html
    assert '<span class="badge medium">medium</span>' in html
    assert "Immediately triage critical findings" in html
    assert "Schedule remediation for high-severity findings" in html
    assert "Review medium-severity findings" in html
    assert "Investigate modified evidence artifacts" in html
    assert "Recover missing evidence artifacts" in html
    assert "1 critical finding(s)" in html
    assert "1 artifact(s) no longer match their registered SHA-256" in html
    assert "2 artifact(s) are absent from the case workspace" in html

    # Anchors must link to the rendered finding-detail targets (ordering fix).
    assert 'class="recommendation-links"' in html
    assert 'href="#finding-detail-f1"' in html
    assert 'href="#finding-detail-f2"' in html
    assert 'href="#finding-detail-f3"' in html
    assert ">Finding f1</a>" in html
    assert "css recommendations-list" not in html.lower()

    # Priority-scoped styling ships with the embedded CSS.
    assert ".recommendation-item.priority-critical" in html
    assert ".recommendation-link" in html


def test_executive_report_recommendations_routine_fallback_and_empty_state() -> None:
    """Low/info-only reports get the routine note; empty reports hide the card."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"

    routine = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-RECS-LOW",
            "report_metrics": {},
            "artifacts": [
                {"id": "f1", "title": "A", "severity": "low"},
                {"id": "f2", "title": "B", "severity": "info"},
            ],
            "evidence_inventory": [],
        },
    )
    assert 'id="recommendations-card"' in routine
    assert "Record routine findings in the case notes" in routine
    assert "1 low and 1 informational finding(s)" in routine

    empty = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-RECS-EMPTY",
            "report_metrics": {},
            "artifacts": [],
            "evidence_inventory": [],
        },
    )
    assert 'id="recommendations-card"' not in empty
    assert "<h2>Prioritized Next-Step Recommendations</h2>" not in empty
    assert 'class="recommendation-item' not in empty


def test_recommendations_derivation_is_unit_testable() -> None:
    """_recommendations derives severity priorities and anchors from rows."""
    from dfs.modules.reporting.html_report import _recommendations

    rows = [
        {"id": "f1", "severity": "critical", "detail_anchor": "finding-detail-f1"},
        {"id": "f2", "severity": "critical", "detail_anchor": "finding-detail-f2"},
        {"id": "f3", "severity": "unknown-severity"},
    ]
    recs = _recommendations(rows, {"summary": {"modified_count": 0, "missing_count": 1}})

    assert [rec["priority"] for rec in recs] == ["critical", "high"]
    assert recs[0]["title"] == "Immediately triage critical findings"
    assert recs[0]["anchors"] == ["finding-detail-f1", "finding-detail-f2"]
    assert recs[1]["title"] == "Recover missing evidence artifacts"

    # Unknown severity maps to info and triggers the routine fallback alone.
    recs_info_only = _recommendations([rows[2]], None)
    assert [rec["priority"] for rec in recs_info_only] == ["low"]
    assert "0 low and 1 informational finding(s)" in recs_info_only[0]["detail"]

    assert _recommendations(None, None) == []


def test_executive_report_collection_timeline_rendering() -> None:
    """Case Summary tab renders a Gantt-style collection timeline by category."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    inventory = [
        {
            "artifact_id": "a1",
            "category": "sms-extract",
            "status": "verified",
            "created_at_utc": "2026-09-01T10:00:00+00:00",
            "device_serial": "EMU-1",
        },
        {
            "artifact_id": "a2",
            "category": "sms-extract",
            "status": "verified",
            "created_at_utc": "2026-09-01T11:30:00+00:00",
            "device_serial": "EMU-1",
        },
        {
            "artifact_id": "a3",
            "category": "apk-analyze",
            "status": "modified",
            "created_at_utc": "2026-09-01T12:15:00+00:00",
            "device_serial": "EMU-2",
        },
        {
            "artifact_id": "a4",
            "category": "timeline",
            "status": "verified",
            "created_at_utc": "not-a-timestamp",
        },
    ]
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-TIMELINE",
            "report_metrics": {},
            "artifacts": [],
            "evidence_inventory": inventory,
        },
    )

    assert 'id="collection-timeline-card"' in html
    assert "Collection Timeline" in html

    # Overall range header spans the parseable timestamps only.
    assert "Range: <code>2026-09-01 10:00:00</code>" in html
    assert "<code>2026-09-01 12:15:00</code> UTC" in html
    assert "3 artifact(s) across 2 categories" in html

    # Bands render per category in first-collection order with swatches.
    assert 'class="timeline-bands"' in html
    assert "sms-extract: 2" in html
    assert "apk-analyze: 1" in html
    assert html.find("sms-extract: 2") < html.find("apk-analyze: 1")
    assert 'class="timeline-band-swatch"' in html
    assert "First collection 2026-09-01 10:00:00" in html
    assert "Last collection 2026-09-01 12:15:00" in html

    # Bars carry hover titles with UTC timestamp and device serial.
    assert 'title="sms-extract \u00b7 2026-09-01 10:00:00 UTC \u00b7 device EMU-1"' in html
    assert 'title="apk-analyze \u00b7 2026-09-01 12:15:00 UTC \u00b7 device EMU-2"' in html
    assert 'style="left: 0.0%;' in html  # first bar pinned at range start

    # Device-aware caption mentions devices.
    assert " and device" in html

    # Malformed timestamps are skipped, not rendered as bars.
    timeline_card = html.split('id="collection-timeline-card"', 1)[1].split(
        '<div class="card">', 1
    )[0]
    assert "not-a-timestamp" not in timeline_card
    assert "timeline: 1" not in timeline_card


def test_executive_report_collection_timeline_empty_state() -> None:
    """Reports without timestamped rows show the timeline empty state."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-TIMELINE-EMPTY",
            "report_metrics": {},
            "artifacts": [{"id": "f1", "severity": "low"}],
            "evidence_inventory": [],
        },
    )

    assert 'id="collection-timeline-card"' in html
    assert "<h2>Collection Timeline</h2>" in html
    assert "No timestamped artifacts available for the collection timeline." in html
    assert 'class="timeline-bands"' not in html


def test_collection_timeline_derivation_is_unit_testable() -> None:
    """_collection_timeline groups bands, positions bars, skips bad rows."""
    from dfs.modules.reporting.html_report import (
        _collection_timeline,
        _collection_timeline_summary,
        _parse_utc_timestamp,
    )

    rows = [
        {"category": "b-cat", "created_at_utc": "2026-09-01T12:00:00Z"},
        {"category": "a-cat", "created_at_utc": "2026-09-01T10:00:00Z"},
        {"category": "a-cat", "created_at_utc": "2026-09-01T11:00:00Z"},
        {"category": "a-cat", "created_at_utc": None},
    ]
    bands = _collection_timeline(rows, None)
    assert [band["category"] for band in bands] == ["a-cat", "b-cat"]
    assert bands[0]["count"] == 2
    assert bands[0]["first"] == "2026-09-01 10:00:00"
    assert bands[0]["last"] == "2026-09-01 11:00:00"
    assert len(bands[0]["bars"]) == 2
    assert bands[0]["bars"][0]["left"] == 0.0
    assert bands[0]["bars"][1]["left"] == 50.0  # midpoint of a 2h span

    # Inventory takes precedence over finding rows.
    inventory = [{"category": "inv-cat", "created_at_utc": "2026-09-02T00:00:00+00:00"}]
    bands_inv = _collection_timeline(rows, inventory)
    assert [band["category"] for band in bands_inv] == ["inv-cat"]

    # Zero-width span (single timestamp) still renders one bar at 0%.
    solo = _collection_timeline(
        [{"category": "solo", "created_at_utc": "2026-09-01T00:00:00Z"}], None
    )
    assert solo[0]["bars"][0]["left"] == 0.0

    # Epoch-number timestamps are supported.
    epoch = _collection_timeline([{"category": "epoch", "created_at_utc": 1788480000}], None)
    assert len(epoch) == 1

    assert _collection_timeline([], None) == []
    assert _collection_timeline(None, None) == []

    summary = _collection_timeline_summary(bands, rows, None)
    assert summary["timeline_total"] == 3
    assert summary["timeline_range_start"] == "2026-09-01 10:00:00"
    assert summary["timeline_range_end"] == "2026-09-01 12:00:00"
    assert summary["timeline_device_count"] == 0

    assert _parse_utc_timestamp("2026-09-01 10:00:00") is not None  # space form
    assert _parse_utc_timestamp("garbage") is None
    assert _parse_utc_timestamp(None) is None
    assert _parse_utc_timestamp(1e18) is None  # out-of-range epoch skipped


def test_executive_report_timeline_device_view_rendering() -> None:
    """Case Summary tab offers a By Device timeline view with a mode toggle."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    inventory = [
        {
            "artifact_id": "a1",
            "category": "sms-extract",
            "status": "verified",
            "created_at_utc": "2026-09-01T10:00:00+00:00",
            "device_serial": "EMU-2",
        },
        {
            "artifact_id": "a2",
            "category": "apk-analyze",
            "status": "verified",
            "created_at_utc": "2026-09-01T11:30:00+00:00",
            "device_serial": "EMU-1",
        },
        {
            "artifact_id": "a3",
            "category": "timeline",
            "status": "verified",
            "created_at_utc": "2026-09-01T12:15:00+00:00",
            "device_serial": "EMU-2",
        },
        {
            "artifact_id": "a4",
            "category": "sms-extract",
            "status": "verified",
            "created_at_utc": "2026-09-01T13:00:00+00:00",
        },
    ]
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-TIMELINE-DEVICE",
            "report_metrics": {},
            "artifacts": [],
            "evidence_inventory": inventory,
        },
    )

    # Toggle controls both views; category view stays the default (active).
    assert 'id="timeline-view-category"' in html
    assert 'id="timeline-view-device"' in html
    assert 'class="timeline-view-btn active" id="timeline-view-category"' in html
    assert "switchTimelineView('category')" in html
    assert "switchTimelineView('device')" in html
    assert "function switchTimelineView" in html

    # Category view remains rendered first and visible; device view hidden.
    cat_index = html.find('id="timeline-bands-category"')
    dev_index = html.find('id="timeline-bands-device"')
    assert 0 < cat_index < dev_index
    assert (
        '<div class="timeline-bands" id="timeline-bands-device" role="img" aria-label="Artifact collection timeline by device: EMU-2: 2, EMU-1: 1, unassigned: 1" hidden>'
        in html
    )

    # Device bands group by serial, ordered by first collection; the row
    # without a serial lands in the trailing "unassigned" band.
    assert "EMU-2: 2" in html
    assert "EMU-1: 1" in html
    assert "unassigned: 1" in html
    assert html.find("EMU-2: 2") < html.find("EMU-1: 1")
    assert html.find("EMU-1: 1") < html.find("unassigned: 1")

    # Device-mode bar titles lead with the row's category, not the band key.
    assert 'title="sms-extract \u00b7 2026-09-01 10:00:00 UTC \u00b7 device EMU-2"' in html
    assert 'title="apk-analyze \u00b7 2026-09-01 11:30:00 UTC \u00b7 device EMU-1"' in html

    # Both views share the same overall range scalars.
    assert "First collection 2026-09-01 10:00:00" in html
    assert "Last collection 2026-09-01 13:00:00" in html


def test_executive_report_timeline_device_view_absent_without_serials() -> None:
    """The By Device toggle is hidden when no row carries a device serial."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    inventory = [
        {
            "artifact_id": "a1",
            "category": "sms-extract",
            "status": "verified",
            "created_at_utc": "2026-09-01T10:00:00+00:00",
        },
    ]
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-TIMELINE-NODEVICE",
            "report_metrics": {},
            "artifacts": [],
            "evidence_inventory": inventory,
        },
    )

    assert 'id="collection-timeline-card"' in html
    assert 'id="timeline-view-category"' in html
    assert 'id="timeline-view-device"' not in html
    assert 'id="timeline-bands-device"' not in html
    assert 'class="timeline-bands"' in html  # category bands still render


def test_collection_timeline_device_grouping_is_unit_testable() -> None:
    """_collection_timeline(group_by='device') bands rows per serial."""
    from dfs.modules.reporting.html_report import _collection_timeline

    rows = [
        {"category": "b-cat", "created_at_utc": "2026-09-01T12:00:00Z", "device_serial": "DEV-B"},
        {"category": "a-cat", "created_at_utc": "2026-09-01T10:00:00Z", "device_serial": "DEV-A"},
        {"category": "a-cat", "created_at_utc": "2026-09-01T11:00:00Z", "device_serial": "DEV-B"},
        {"category": "a-cat", "created_at_utc": "2026-09-01T12:30:00Z"},
        {"category": "a-cat", "created_at_utc": None, "device_serial": "DEV-B"},
    ]

    bands = _collection_timeline(rows, None, group_by="device")
    assert [band["category"] for band in bands] == ["DEV-A", "DEV-B", "unassigned"]
    assert bands[0]["count"] == 1
    assert bands[1]["count"] == 2
    assert bands[1]["bars"][0]["title"].startswith("a-cat \u00b7 2026-09-01 11:00:00")
    assert bands[1]["bars"][1]["title"].startswith("b-cat \u00b7 2026-09-01 12:00:00")
    assert bands[2]["label"] == "unassigned: 1"

    # Default grouping is unchanged.
    by_category = _collection_timeline(rows, None)
    assert [band["category"] for band in by_category] == ["a-cat", "b-cat"]

    # Unknown grouping mode falls back to category.
    fallback = _collection_timeline(rows, None, group_by="nonsense")
    assert [band["category"] for band in fallback] == ["a-cat", "b-cat"]

    # Inventory precedence holds in device mode too.
    inventory = [
        {
            "category": "inv-cat",
            "created_at_utc": "2026-09-02T00:00:00+00:00",
            "device_serial": "INV-1",
        }
    ]
    assert [
        band["category"] for band in _collection_timeline(rows, inventory, group_by="device")
    ] == ["INV-1"]

    assert _collection_timeline([], None, group_by="device") == []
    assert _collection_timeline(None, None, group_by="device") == []


def _chain_inventory() -> list[dict[str, object]]:
    """A small artifact graph: a1 roots, a2/a4 depend on a1, a3 depends on a2."""
    return [
        {
            "artifact_id": "a1",
            "path": "evidence/a1.json",
            "category": "apk-analyze",
            "status": "verified",
            "created_at_utc": "2026-09-01 10:00:00",
            "parent_artifact_ids": [],
        },
        {
            "artifact_id": "a2",
            "path": "evidence/a2.json",
            "category": "sms-extract",
            "status": "verified",
            "created_at_utc": "2026-09-01 10:05:00",
            "parent_artifact_ids": ["a1"],
        },
        {
            "artifact_id": "a3",
            "path": "evidence/a3.json",
            "category": "timeline",
            "status": "modified",
            "created_at_utc": "2026-09-01 10:10:00",
            "parent_artifact_ids": ["a2"],
        },
        {
            "artifact_id": "a4",
            "path": "evidence/a4.json",
            "category": "apk-analyze",
            "status": "missing",
            "created_at_utc": "2026-09-01 10:15:00",
            "parent_artifact_ids": ["a1"],
        },
    ]


def test_evidence_chain_builds_dependency_tree_with_geometry() -> None:
    """Nodes get longest-path depths, stable rows, and precomputed coordinates."""
    chain = _evidence_chain(_chain_inventory())
    assert chain["empty"] is False
    assert chain["node_count"] == 4
    assert chain["edge_count"] == 3
    assert chain["hidden_count"] == 0

    by_id = {node["id"]: node for node in chain["nodes"]}
    assert {aid: by_id[aid]["depth"] for aid in ("a1", "a2", "a3", "a4")} == {
        "a1": 0,
        "a2": 1,
        "a3": 2,
        "a4": 1,
    }
    assert by_id["a1"]["is_root"] is True
    assert by_id["a2"]["is_root"] is False

    # Deeper nodes sit further right; later rows sit further down.
    assert by_id["a3"]["x"] > by_id["a2"]["x"] > by_id["a1"]["x"]
    assert by_id["a4"]["y"] > by_id["a2"]["y"]
    assert chain["width"] > 0 and chain["height"] > 0

    # Nodes carry render fields used by the template.
    assert by_id["a1"]["detail_anchor"] == "artifact-detail-a1"
    assert by_id["a1"]["w"] > 0 and by_id["a1"]["h"] > 0
    assert by_id["a3"]["status_color"] == "#ef4444"  # modified
    assert "verified" in by_id["a3"]["title"] or "modified" in by_id["a3"]["title"]


def test_evidence_chain_highlights_custody_path() -> None:
    """Edges between chain-consecutive artifacts are flagged as custody links."""
    integrity = {
        "custody_chain": {
            "verification": {"status": "verified"},
            "chain_head_sha256": "abcdef0123456789" * 4,
        }
    }
    chain = _evidence_chain(_chain_inventory(), integrity)

    # Inventory order a1→a2→a3→a4 is the custody sequence; a1→a2 and a2→a3 are
    # both dependency edges AND consecutive chain steps, so they highlight.
    edges = {(edge["parent_id"], edge["child_id"]): edge for edge in chain["edges"]}
    assert edges[("a1", "a2")]["on_chain"] is True
    assert edges[("a2", "a3")]["on_chain"] is True
    # a1→a4 skips a step in the chain, so it is a plain dependency edge.
    assert edges[("a1", "a4")]["on_chain"] is False
    assert chain["custody_edge_count"] == 2
    assert chain["chain_path"] == ["a1", "a2", "a3", "a4"]

    # Endpoints of highlighted edges are flagged for the amber ring.
    by_id = {node["id"]: node for node in chain["nodes"]}
    assert by_id["a1"]["on_custody_link"] is True
    assert by_id["a2"]["on_custody_link"] is True
    assert by_id["a4"]["on_custody_link"] is False

    assert chain["chain_status"] == "verified"
    assert chain["chain_head_short"] == "abcdef012345678…"


def test_evidence_chain_cycle_safety_and_cap() -> None:
    """Cyclic parent links terminate, and oversized graphs are capped."""
    cyclic = [
        {"artifact_id": "c1", "path": "c1", "parent_artifact_ids": ["c2"]},
        {"artifact_id": "c2", "path": "c2", "parent_artifact_ids": ["c1"]},
    ]
    chain = _evidence_chain(cyclic)
    assert chain["empty"] is False
    assert chain["node_count"] == 2
    assert chain["edge_count"] == 2  # both directions resolved

    huge = [
        {
            "artifact_id": f"x{i:03d}",
            "path": f"x{i:03d}",
            "parent_artifact_ids": [f"x{i - 1:03d}"] if i else [],
        }
        for i in range(75)
    ]
    capped = _evidence_chain(huge)
    assert capped["node_count"] == 60
    assert capped["hidden_count"] == 15
    assert all(
        edge["parent_id"] in {node["id"] for node in capped["nodes"]} for edge in capped["edges"]
    )


def test_chain_cap_does_not_promote_a_hidden_parent_to_root() -> None:
    """A child whose parent fell outside the cap is not a dependency-free origin.

    ``selected = list(nodes)[:_CHAIN_MAX_NODES]`` then ``if parent_id in present``
    left the parent list empty, so ``is_root`` became True and the rendered tree
    asserted that an artifact with a parent had none.
    """
    inventory = [
        {
            "artifact_id": f"a{index}",
            "path": f"a{index}",
            "parent_artifact_ids": ["a90"] if index == 2 else [],
        }
        for index in range(70)
    ]

    chain = _evidence_chain(inventory)

    child = next(node for node in chain["nodes"] if node["id"] == "a2")
    assert child["is_root"] is False
    assert child["hidden_parent"] is True
    assert chain["hidden_count"] == 10

    root = next(node for node in chain["nodes"] if node["id"] == "a0")
    assert root["is_root"] is True
    assert root["hidden_parent"] is False


def test_a_capped_parent_is_marked_not_drawn_as_a_root() -> None:
    """Not being a root is not enough: the node has to say why it has no edge.

    ``is_root`` false only stopped the render drawing a dependency-free origin;
    the node still appeared as a plain box with no incoming edge, which is what
    an artifact whose parents were never registered looks like. The cap has to
    be visible on the node, in the summary and in the legend.
    """
    # One chain, so a0 is the only real source, and a2 also names a90 — far
    # outside the first 60 registered artifacts — as a second parent.
    inventory = [
        {
            "artifact_id": f"a{index}",
            "path": f"a{index}",
            "parent_artifact_ids": (
                [f"a{index - 1}", "a90"] if index == 2 else ([f"a{index - 1}"] if index else [])
            ),
        }
        for index in range(70)
    ]

    chain = _evidence_chain(inventory)
    child = next(node for node in chain["nodes"] if node["id"] == "a2")
    assert child["hidden_parent_count"] == 1
    assert child["parents"] == ["a1"]
    assert chain["hidden_parent_edges"] == 1
    assert "parent outside the cap" in child["title"]

    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-CAPPED",
            "report_metrics": {},
            "artifacts": [],
            "evidence_inventory": inventory,
            "integrity": {"custody_chain": {"verification": {"status": "verified"}}},
        },
    )

    # The stub edge is the visible marker on the node itself.
    assert html.count('class="chain-edge hidden-parent"') == 1
    assert "parent outside the cap (not shown)" in html  # legend
    assert "<strong>1</strong> parent link(s) point at artifacts outside the cap" in html
    # Only a0, with no parents at all, is drawn as a source: a2 keeps its parent
    # edge to a1, and its capped parent is a stub rather than an origin.
    assert html.count('stroke-dasharray="4 3"') == 1


def test_evidence_chain_empty_and_invalid_inputs() -> None:
    """No inventory or non-list input yields the empty state."""
    for source in ([], None, "nope", [{"artifact_id": ""}]):
        chain = _evidence_chain(source)
        assert chain["empty"] is True
        assert chain["nodes"] == []
        assert chain["edges"] == []


def test_executive_report_evidence_chain_renders_tree() -> None:
    """The Evidence Chain tab renders the SVG tree and custody path badges."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    integrity = {"custody_chain": {"verification": {"status": "verified"}}}
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-CHAIN",
            "report_metrics": {},
            "artifacts": [],
            "evidence_inventory": _chain_inventory(),
            "integrity": integrity,
        },
    )

    assert "tab-btn-chain" in html
    assert 'id="evidence-chain-card"' in html
    assert 'class="evidence-chain-svg"' in html
    assert "4 artifact(s)" in html
    assert "3 parent link(s)" in html
    assert "2 custody link(s)" in html

    # One node group and one edge path per artifact relationship.
    assert html.count('class="chain-node-bg"') == 4
    assert html.count('class="chain-edge') == 3  # prefix covers plain + custody edges
    assert html.count('class="chain-edge custody"') == 2

    # Nodes link to the anchored evidence inventory rows.
    assert 'href="#artifact-detail-a1"' in html
    assert 'href="#artifact-detail-a4"' in html

    # Chain status, custody path badges, and legend render.
    assert "Chain of custody: verified" in html
    assert "Custody Path" in html
    assert 'class="badge info chain-step"' in html
    assert "a1" in html and "a4" in html
    assert "custody chain path" in html  # legend entry


def test_the_evidence_chain_shows_the_case_record_verdict() -> None:
    """A broken audit trail must not render beside a green custody badge.

    The badge followed ``custody_chain_status`` only, so a case whose event log was
    tampered with still read ``verified`` to whoever opened the report (scan F-2).
    """
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    integrity = {
        "custody_chain": {"verification": {"status": "verified"}},
        "summary": {"custody_chain_status": "verified", "case_record_status": "invalid"},
    }
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-RECORD",
            "report_metrics": {},
            "artifacts": [],
            "evidence_inventory": _chain_inventory(),
            "integrity": integrity,
        },
    )

    assert "Chain of custody: verified" in html
    assert "Case record: invalid" in html
    assert 'class="badge critical">Case record: invalid' in html


def test_executive_report_evidence_chain_empty_state() -> None:
    """Reports without an inventory show the chain empty state, not a blank SVG."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-CHAIN-EMPTY",
            "report_metrics": {},
            "artifacts": [],
            "evidence_inventory": [],
        },
    )

    assert 'id="evidence-chain-card"' in html
    assert "No artifact dependency data available for an evidence chain." in html
    assert 'class="evidence-chain-svg"' not in html


# ---------------------------------------------------------------------------
# Expandable artifact record rows (full hash / size / parents / children)
# ---------------------------------------------------------------------------


def test_prepare_context_attaches_child_ids() -> None:
    """_prepare_context enriches inventory rows with child_artifact_ids."""
    from dfs.modules.reporting.html_report import _prepare_context

    inventory = [
        {
            "artifact_id": "artifact-0001",
            "path": "derived/a.json",
            "category": "case-enrichment",
            "source_command": "case enrich",
            "device_serial": None,
            "created_at_utc": "2026-01-01 00:00:00 UTC",
            "recorded_sha256": "a" * 64,
            "current_sha256": "a" * 64,
            "recorded_size_bytes": 1,
            "current_size_bytes": 1,
            "exists": True,
            "status": "verified",
            "input_paths": [],
            "parent_artifact_ids": [],
            "metadata": {},
            "description": None,
        },
        {
            "artifact_id": "artifact-0002",
            "path": "reports/b.html",
            "category": "report-html",
            "source_command": "report generate",
            "device_serial": None,
            "created_at_utc": "2026-01-01 00:00:01 UTC",
            "recorded_sha256": "b" * 64,
            "current_sha256": "b" * 64,
            "recorded_size_bytes": 2,
            "current_size_bytes": 2,
            "exists": True,
            "status": "verified",
            "input_paths": [],
            "parent_artifact_ids": ["artifact-0001"],
            "metadata": {},
            "description": None,
        },
    ]
    prepared = _prepare_context(
        {
            "case_id": "CASE-X",
            "artifacts": inventory,
            "evidence_inventory": inventory,
            "integrity": {},
            "generated_at": "2026-01-01 00:00:00 UTC",
        }
    )
    rows = {r["artifact_id"]: r for r in prepared["evidence_inventory"]}
    assert rows["artifact-0001"]["child_artifact_ids"] == ["artifact-0002"]
    assert rows["artifact-0002"]["child_artifact_ids"] == []


def test_report_evidence_inventory_shows_full_artifact_record(tmp_path: pathlib.Path) -> None:
    """Executive + technical reports render an expandable full record per artifact.

    Regression: artifact rows only showed id/category/status/path — the full
    record (hash, size, parents, children) required the Case module. Now each
    Evidence Inventory row carries a toggle that reveals the complete record.
    """
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-REC", examiner="Examiner", title="Full record"
    )
    raw = case_dir / "evidence" / "raw.json"
    raw.write_text('{"x": 1}', encoding="utf-8")
    register_case_artifact(
        case_dir=case_dir,
        path=raw,
        category="collection",
        source_command="collect.raw",
        description="Raw collection output",
    )
    report = case_dir / "reports" / "technical_REC.html"
    report.write_text("<html></html>", encoding="utf-8")
    register_case_artifact(
        case_dir=case_dir,
        path=report,
        category="report-html",
        source_command="report generate",
        parent_artifact_ids=["artifact-0001"],
        description="Technical report",
    )

    context = build_report_context(case_id=None, artifacts=[], case_dir=case_dir)
    rows = {r["artifact_id"]: r for r in context["evidence_inventory"]}
    child_row = next(r for r in rows.values() if r["parent_artifact_ids"])
    parent_id = child_row["parent_artifact_ids"][0]

    template_root = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    executive = render_html_report(template_root / "executive_report.html", context)
    technical = render_html_report(template_root / "technical_report.html", context)

    for html in (executive, technical):
        assert 'class="row-toggle"' in html
        assert html.count('class="artifact-detail-row"') == len(rows)
        # Full recorded hash and human-readable size are in the record
        assert child_row["recorded_sha256"] in html
        assert f"{child_row['recorded_size_bytes']:,} bytes" in html
        # Parents and children render as anchored links
        assert f'href="#artifact-detail-{parent_id}"' in html
        # The expand/collapse script is wired
        assert ".row-toggle" in html.split("<script>")[-1]

    # The executive report's filter treats detail rows as attached to parents
    exec_script = executive.split("<script>")[-1]
    assert "artifact-detail-row" in exec_script
    assert "previousElementSibling" in exec_script


# --- Frida Session Replay (plan item #13) ---


def _frida_replay_case(case_dir: pathlib.Path) -> dict:
    """Create a case with one runtime session, four events, and one script."""
    from dfs.core.case import (
        add_case_runtime_session_script,
        create_case_workspace,
        record_case_runtime_session_event,
        start_case_runtime_session,
    )

    create_case_workspace(
        case_dir=case_dir,
        case_id="CASE-FRIDA",
        examiner="Examiner",
        title="Frida Replay",
    )
    session = start_case_runtime_session(
        case_dir,
        name="SSL Bypass",
        app_id="com.example.app",
        session_kind="hook",
        attach_mode="spawn",
        device_id="emulator-5554",
        metadata={"preflight": {"status": "ok"}},
    )
    events = [
        {
            "timestamp_utc": "2026-09-10 12:00:01+00:00",
            "event_type": "message",
            "level": "info",
            "message": "[ssl_bypass] SSLContext.init overridden",
        },
        {
            "timestamp_utc": "2026-09-10 12:00:02+00:00",
            "event_type": "message",
            "level": "info",
            "message": "[ssl_bypass] TrustManagerImpl.checkTrustedRecursive bypassed",
        },
        {
            "timestamp_utc": "2026-09-10 12:00:03+00:00",
            "event_type": "error",
            "level": "error",
            "message": "[ssl_bypass] OkHttp not available: hook error",
        },
        {
            "timestamp_utc": "2026-09-10 12:00:04+00:00",
            "event_type": "message",
            "level": "info",
            "message": "CALL com.example.app.MainActivity.onCreate",
        },
    ]
    for event in events:
        record_case_runtime_session_event(case_dir, session_id=session.session_id, event=event)
    script = case_dir / "bypass.js"
    script.write_text("Java.perform(function(){ send('ok'); });", encoding="utf-8")
    add_case_runtime_session_script(
        case_dir,
        session_id=session.session_id,
        label="ssl-bypass",
        path=str(script),
        source_command="runtime.session --script bypass.js",
    )
    return {"session": session, "events": events}


def test_runtime_session_replay_context(tmp_path: pathlib.Path) -> None:
    fixture = _frida_replay_case(tmp_path / "case")
    context = build_report_context(case_id=None, artifacts=[], case_dir=tmp_path / "case")

    replays = context["runtime_session_replays"]
    assert len(replays) == 1
    replay = replays[0]
    summary = replay["session"]
    assert summary["session_id"] == fixture["session"].session_id
    assert summary["name"] == "SSL Bypass"
    assert summary["app_id"] == "com.example.app"
    assert summary["status_class"] == "info"  # "created" status maps to the neutral badge

    # Events arrive in recording order, decorated with a terminal-line class.
    assert [event["message"] for event in replay["events"]] == [
        event["message"] for event in fixture["events"]
    ]
    assert [event["line_class"] for event in replay["events"]] == [
        "info",
        "info",
        "error",
        "info",
    ]

    # Hooked functions derived from both [tag] Class.method and CALL Class.method.
    assert replay["hooked_functions"] == [
        "SSLContext.init",
        "TrustManagerImpl.checkTrustedRecursive",
        "com.example.app.MainActivity.onCreate",
    ]
    assert replay["hooked_function_more"] == 0

    # Telemetry and script inventory.
    assert replay["telemetry"]["levels"] == {"info": 3, "error": 1}
    assert replay["telemetry"]["types"] == {"message": 3, "error": 1}
    script = replay["scripts"][0]
    assert script["label"] == "ssl-bypass"
    assert len(script["sha256"]) == 64
    assert script["sha256_short"] == script["sha256"][:12]


def test_extract_hooked_functions_skips_noise() -> None:
    from dfs.modules.reporting.context import _extract_hooked_functions

    events = [
        {"event_type": "message", "level": "info", "message": "[debug_bypass] ptrace blocked"},
        {
            "event_type": "message",
            "level": "info",
            "message": "Tracing com.example.app.MainActivity methods: *",
        },
        {"event_type": "connected", "level": "info", "message": "Attached to com.example.app"},
        {
            "event_type": "message",
            "level": "info",
            "message": "[ssl_bypass] SSLContext.init overridden",
        },
        {
            "event_type": "message",
            "level": "info",
            "message": "[ssl_bypass] SSLContext.init overridden",
        },
        {"event_type": "message", "level": "info", "message": "Trace error: something broke"},
    ]
    functions, more = _extract_hooked_functions(events)
    assert functions == ["SSLContext.init"]
    assert more == 0


def test_extract_hooked_functions_cap_and_more() -> None:
    from dfs.modules.reporting.context import _extract_hooked_functions

    events = [
        {"event_type": "message", "level": "info", "message": f"CALL com.example.Class.method{i}"}
        for i in range(20)
    ]
    functions, more = _extract_hooked_functions(events)
    assert len(functions) == 12
    assert more == 8


def test_executive_report_renders_frida_session_replay(tmp_path: pathlib.Path) -> None:
    fixture = _frida_replay_case(tmp_path / "case")
    context = build_report_context(case_id=None, artifacts=[], case_dir=tmp_path / "case")
    template_root = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"

    html = render_html_report(template_root / "executive_report.html", context)

    assert "Frida Session Replay" in html
    assert fixture["session"].session_id in html
    assert "SSL Bypass" in html
    assert "SSLContext.init" in html
    assert "TrustManagerImpl.checkTrustedRecursive" in html
    assert "com.example.app.MainActivity.onCreate" in html
    assert 'class="terminal-line error"' in html
    assert "ssl-bypass" in html
    assert '"runtime_sessions"' in html  # export payload carries the replays


def test_technical_report_renders_frida_session_replay(tmp_path: pathlib.Path) -> None:
    fixture = _frida_replay_case(tmp_path / "case")
    context = build_report_context(case_id=None, artifacts=[], case_dir=tmp_path / "case")
    template_root = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"

    html = render_html_report(template_root / "technical_report.html", context)

    assert fixture["session"].session_id in html
    assert "SSLContext.init" in html
    assert 'class="terminal-line error"' in html


def test_executive_report_frida_tab_empty_state(tmp_path: pathlib.Path) -> None:
    create_case_workspace(
        case_dir=tmp_path / "case",
        case_id="CASE-FRIDA-EMPTY",
        examiner="Examiner",
        title="No sessions",
    )
    context = build_report_context(case_id=None, artifacts=[], case_dir=tmp_path / "case")
    template_root = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"

    html = render_html_report(template_root / "executive_report.html", context)

    assert "Frida Session Replay" in html
    assert "No Frida runtime sessions have been recorded" in html


# --- MITM / HTTP Traffic Analysis (plan item #14) ---


def _traffic_analysis_payload() -> dict:
    """A realistic network-analysis JSON payload mirroring the engine output."""
    return {
        "pcap": "evidence/network_capture_abc123.pcap",
        "total_packets": 4821,
        "protocols": {"tcp": 3401, "udp": 1420},
        "top_ports": [{"name": "443", "count": 2100}],
        "hosts": ["api.example.com", "cdn.example.net"],
        "http": {
            "request_count": 12,
            "response_count": 7,
            "host_count": 2,
            "top_methods": [{"name": "GET", "count": 9}],
            "top_status_codes": [{"name": "200", "count": 5}],
            "hosts": ["api.example.com"],
            "requests": [
                {
                    "method": "GET",
                    "path": "/v1/users",
                    "host": "api.example.com",
                    "url": "https://api.example.com/v1/users?id=1",
                    "content_type": "application/json",
                    "parameter_keys": ["id"],
                },
                {
                    "method": "POST",
                    "path": "/v1/login",
                    "host": "api.example.com",
                    "url": "https://api.example.com/v1/login",
                    "content_type": "application/x-www-form-urlencoded",
                    "parameter_keys": [],
                },
            ],
            "responses": [
                {
                    "status_code": "200",
                    "reason": "OK",
                    "content_type": "application/json",
                    "location": None,
                },
                {
                    "status_code": "302",
                    "reason": "Found",
                    "content_type": "text/html",
                    "location": "https://api.example.com/sso",
                },
                {
                    "status_code": "503",
                    "reason": "Service Unavailable",
                    "content_type": "text/plain",
                    "location": None,
                },
            ],
        },
        "tls": {
            "server_name_count": 2,
            "server_names": ["api.example.com", "cdn.example.net"],
            "top_server_names": [{"name": "api.example.com", "count": 2}],
            "alpn": [{"name": "h2", "count": 2}],
        },
        "dns": {
            "query_count": 3,
            "top_domains": [{"name": "api.example.com", "count": 2}],
            "top_answers": [{"name": "93.184.216.34", "count": 1}],
            "domains": ["api.example.com"],
        },
        "connections": {
            "node_count": 3,
            "edge_count": 2,
            "top_destinations": [{"name": "api.example.com", "count": 2}],
            "edges": [
                {
                    "src": "10.0.0.5",
                    "dst": "93.184.216.34",
                    "protocol": "tcp",
                    "source_port": 41000,
                    "dest_port": 443,
                    "packet_count": 180,
                    "byte_count": 22000,
                }
            ],
        },
        "endpoints": [
            {
                "endpoint": "https://api.example.com/v1/users?id=1",
                "method": "GET",
                "host": "api.example.com",
                "parameter_keys": ["id"],
                "pattern": "/v1/users",
            }
        ],
        "endpoint_groups": [{"host": "api.example.com", "count": 2}],
        "parameter_keys": ["id"],
        "review_notes": [
            "Cleartext HTTP requests were observed in the capture preview.",
            "TLS SNI metadata is available; compare hosts and endpoints for certificate-bound API surfaces.",
        ],
        "summary": {
            "input_path": "evidence/network_capture_abc123.pcap",
            "host_count": 2,
            "protocol_count": 2,
            "endpoint_count": 1,
            "http_request_count": 12,
            "http_response_count": 7,
            "dns_query_count": 3,
            "tls_server_name_count": 2,
            "connection_edge_count": 2,
            "parameter_key_count": 1,
        },
    }


def _register_traffic_analysis(
    case_dir: pathlib.Path, *, category: str = "network-analysis"
) -> None:
    import json

    payload = _traffic_analysis_payload()
    out = case_dir / "derived" / f"network_{category}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload), encoding="utf-8")
    register_case_artifact(
        case_dir=case_dir,
        path=out,
        category=category,
        source_command="network analyze"
        if category == "network-analysis"
        else "network api-discovery",
        input_paths=["evidence/network_capture_abc123.pcap"],
        metadata={"pcap": "evidence/network_capture_abc123.pcap"},
    )


def test_traffic_analysis_context(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-MITM", examiner="Examiner", title="MITM Report"
    )
    _register_traffic_analysis(case_dir)

    context = build_report_context(case_id=None, artifacts=[], case_dir=case_dir)
    analyses = context["traffic_analyses"]
    assert len(analyses) == 1
    analysis = analyses[0]

    assert analysis["category_label"] == "Traffic Analysis"
    assert analysis["source_command"] == "network analyze"
    assert analysis["metrics"] == {
        "total_packets": 4821,
        "request_count": 12,
        "response_count": 7,
        "host_count": 2,
        "dns_query_count": 3,
        "tls_server_name_count": 2,
        "connection_edge_count": 2,
        "endpoint_count": 1,
        "protocol_count": 2,
        "parameter_key_count": 1,
    }
    assert analysis["protocols"] == [
        {"name": "tcp", "count": 3401},
        {"name": "udp", "count": 1420},
    ]
    assert analysis["http"]["requests"][0]["url"] == "https://api.example.com/v1/users?id=1"
    assert [row["status_class"] for row in analysis["http"]["responses"]] == [
        "low",
        "info",
        "high",
    ]
    assert analysis["tls"]["server_names"] == ["api.example.com", "cdn.example.net"]
    assert analysis["tls"]["alpn"][0]["name"] == "h2"
    assert analysis["connections"]["edges"][0]["dest_port"] == 443
    assert analysis["endpoints"][0]["method"] == "GET"
    assert "TLS SNI metadata is available" in analysis["review_notes"][1]
    assert context["traffic_summary"]["request_count"] == 12
    assert context["traffic_summary"]["total_packets"] == 4821


def test_traffic_analysis_api_discovery_label(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-MITM", examiner="Examiner", title="MITM Report"
    )
    _register_traffic_analysis(case_dir, category="network-api-discovery")

    context = build_report_context(case_id=None, artifacts=[], case_dir=case_dir)
    assert context["traffic_analyses"][0]["category_label"] == "API Discovery"


def test_traffic_analysis_skips_missing_or_invalid_json(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-MITM", examiner="Examiner", title="MITM Report"
    )
    missing = case_dir / "derived" / "missing.json"
    missing.parent.mkdir(parents=True, exist_ok=True)
    missing.write_text("{}", encoding="utf-8")
    register_case_artifact(
        case_dir=case_dir,
        path=missing,
        category="network-analysis",
        source_command="network analyze",
    )
    missing.unlink()  # simulate an artifact whose file was later removed
    broken = case_dir / "derived" / "broken.json"
    broken.write_text("{", encoding="utf-8")
    register_case_artifact(
        case_dir=case_dir,
        path=broken,
        category="network-analysis",
        source_command="network analyze",
    )

    context = build_report_context(case_id=None, artifacts=[], case_dir=case_dir)
    assert context["traffic_analyses"] == []
    assert context["traffic_summary"]["analysis_count"] == 0


def test_executive_report_renders_traffic_tab(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-MITM", examiner="Examiner", title="MITM Report"
    )
    _register_traffic_analysis(case_dir)
    context = build_report_context(case_id=None, artifacts=[], case_dir=case_dir)
    template_root = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"

    html = render_html_report(template_root / "executive_report.html", context)

    assert "Network Traffic" in html
    assert 'id="tab-btn-network"' in html
    assert 'id="tab-network"' in html
    assert "MITM / HTTP Traffic Analysis" in html
    assert "api.example.com/v1/users?id=1" in html
    assert "POST" in html
    assert "badge low" in html  # 200
    assert "badge high" in html  # 503
    assert "cdn.example.net" in html
    assert "ALPN Protocols" in html
    assert "93.184.216.34" in html
    assert "10.0.0.5" in html
    assert "Review Notes" in html
    assert "Cleartext HTTP requests were observed" in html
    assert '"traffic_analyses"' in html  # export payload carries the analyses


def test_executive_report_traffic_tab_empty_state(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-MITM-EMPTY", examiner="Examiner", title="No traffic"
    )
    context = build_report_context(case_id=None, artifacts=[], case_dir=case_dir)
    template_root = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"

    html = render_html_report(template_root / "executive_report.html", context)

    assert "Network Traffic" in html
    assert "No network traffic analyses are registered" in html


def test_executive_report_traffic_tab_lists_unanalysed_capture(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-MITM", examiner="Examiner", title="MITM Report"
    )
    capture = case_dir / "evidence" / "network_capture_abc123.pcap"
    capture.parent.mkdir(parents=True, exist_ok=True)
    capture.write_bytes(b"\x0a\x0d\x0d\x0a" * 4)
    register_case_artifact(
        case_dir=case_dir,
        path=capture,
        category="network-capture",
        source_command="network capture",
        device_serial="abc123",
    )
    context = build_report_context(case_id=None, artifacts=[], case_dir=case_dir)
    assert len(context["traffic_captures"]) == 1
    assert context["traffic_summary"]["capture_count"] == 1

    template_root = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(template_root / "executive_report.html", context)
    assert "capture artifact(s) registered without an analysis" in html


# --- APK Analysis Results (plan item #15) ---


def _apk_analysis_payload() -> dict:
    """A realistic apk-analysis JSON payload mirroring the engine output."""
    manifest = {
        "package": "com.example.app",
        "app_name": "ExampleApp",
        "main_activity": "com.example.app.MainActivity",
        "version_name": "2.4.1",
        "version_code": "241",
        "sdk": {"min": 23, "target": 31, "max": 34},
        "debuggable": False,
        "allow_backup": True,
        "uses_cleartext_traffic": True,
        "network_security_config": "res/xml/network_security_config.xml",
        "permissions": [
            "android.permission.INTERNET",
            "android.permission.READ_SMS",
            "android.permission.RECORD_AUDIO",
            "android.permission.CAMERA",
        ],
        "uses_libraries": ["com.google.android.gms:play-services-base"],
        "features": ["android.hardware.camera"],
        "deeplinks": ["example://app/home"],
        "activities": ["com.example.app.MainActivity"],
        "services": [],
        "receivers": [],
        "providers": [],
        "component_summary": {"exported_total": 2, "browsable_deeplink_total": 1},
        "signing": {
            "schemes": {"v1": True, "v2": True, "v3": True, "v4": False},
            "scheme_count": 3,
            "certificates": [
                {
                    "subject": "CN=Android Debug",
                    "issuer": "CN=Android Debug",
                    "serial_number": "0x1",
                    "signature_algorithm": "SHA256withRSA",
                    "sha256": "a" * 64,
                    "is_debug_or_test": True,
                }
            ],
            "has_debug_or_test_certificate": True,
            "signature_algorithms": ["SHA256withRSA"],
            "meta_inf_signers": [],
            "signer_lineage": [],
            "lineage_count": 0,
            "rotation_capable": True,
            "strict_verification": {
                "status": "warn",
                "findings": [
                    {
                        "id": "debug-or-test-keys",
                        "severity": "warn",
                        "title": "Debug/test signing indicators detected",
                        "message": "The signer metadata looks like debug signing.",
                    }
                ],
                "recommended_next": "Treat the APK as non-production until release signing can be confirmed independently.",
            },
        },
        "string_analysis": {
            "stats": {
                "scanned_file_count": 12,
                "url_count": 2,
                "host_count": 1,
                "secret_indicator_count": 1,
                "certificate_pin_indicator_count": 1,
                "library_count": 2,
                "tracker_count": 1,
                "code_signal_count": 2,
                "native_library_count": 1,
                "jni_entry_point_count": 3,
            },
            "urls": [{"file": "classes.dex", "url": "https://api.example.com/v1"}],
            "hosts": [{"file": "classes.dex", "host": "api.example.com"}],
            "hardcoded_secret_indicators": [{"file": "classes.dex", "preview": "API_KEY=********"}],
            "certificate_pin_indicators": [{"file": "classes.dex", "preview": "sha256/********"}],
            "code_signals": [
                {
                    "id": "crypto-ecb-mode",
                    "label": "ECB cryptography mode",
                    "severity": "high",
                    "rationale": "Strings reference AES/ECB.",
                    "evidence": [{"file": "classes.dex", "preview": "AES/ECB"}],
                },
                {
                    "id": "frida-detection",
                    "label": "Frida detection indicators",
                    "severity": "low",
                    "rationale": "Strings reference Frida.",
                    "evidence": [{"file": "lib/x86/libapp.so", "preview": "frida"}],
                },
            ],
            "native_libraries": [
                {
                    "file": "lib/arm64-v8a/libnative.so",
                    "abi": "arm64-v8a",
                    "name": "libnative.so",
                    "size_bytes": 100,
                    "jni_entry_point_count": 3,
                    "jni_entry_points": ["Java_com_example_Native_hello"],
                }
            ],
        },
    }
    return {
        "package": "com.example.app",
        "manifest": manifest,
        "findings": [
            {"id": "debuggable", "severity": "high", "title": "App is debuggable", "details": {}},
            {
                "id": "allow_backup",
                "severity": "medium",
                "title": "AllowBackup enabled",
                "details": {},
            },
        ],
        "permission_risk": {
            "score": 19,
            "risks": [
                {"permission": "android.permission.READ_SMS", "severity": "high", "score": 10},
                {"permission": "android.permission.RECORD_AUDIO", "severity": "high", "score": 9},
            ],
        },
        "risk_summary": {"score": 64, "level": "high", "base_static_score": 64},
        "mastg": {"mastg_ids": []},
        "dex_headers": [{"file": "classes.dex", "header": {"magic": "dex 035"}}],
    }


def _register_apk_artifact(
    case_dir: pathlib.Path, payload: dict, *, category: str, source_command: str, name: str
) -> None:
    import json

    out = case_dir / "derived" / name
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload), encoding="utf-8")
    register_case_artifact(
        case_dir=case_dir,
        path=out,
        category=category,
        source_command=source_command,
        input_paths=["evidence/app.apk"],
    )


def test_apk_analysis_context(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-APK", examiner="Examiner", title="APK Report"
    )
    _register_apk_artifact(
        case_dir,
        _apk_analysis_payload(),
        category="apk-analysis",
        source_command="apk analyze",
        name="analysis.json",
    )

    context = build_report_context(case_id=None, artifacts=[], case_dir=case_dir)
    analyses = context["apk_analyses"]
    assert len(analyses) == 1
    apk = analyses[0]

    assert apk["package"] == "com.example.app"
    assert apk["app_name"] == "ExampleApp"
    assert apk["version_name"] == "2.4.1"
    assert apk["version_code"] == "241"
    assert apk["risk_level"] == "high"
    assert apk["risk_score"] == 64
    # Falsy flag values survive the merge (debuggable=False is preserved).
    assert {row["label"]: row["enabled"] for row in apk["flags"]} == {
        "Debuggable": False,
        "AllowBackup": True,
        "Cleartext traffic": True,
        "Network security config": True,
    }
    assert apk["sdk"] == {"min": 23, "target": 31, "max": 34}
    assert apk["exported_total"] == 2
    assert len(apk["permissions"]) == 4
    assert apk["permission_risk"]["score"] == 19
    assert [(r["permission"], r["severity"]) for r in apk["permission_risk"]["risks"]] == [
        ("android.permission.READ_SMS", "high"),
        ("android.permission.RECORD_AUDIO", "high"),
    ]
    assert apk["signing_view"]["schemes"] == {"v1": True, "v2": True, "v3": True, "v4": False}
    assert apk["signing_view"]["certificates"][0]["subject"] == "CN=Android Debug"
    assert apk["signing_view"]["certificates"][0]["sha256_short"] == "a" * 12
    assert apk["signing_view"]["strict_verification"]["status"] == "warn"
    assert apk["string_stats"][0] == {"name": "Scanned files", "count": 12}
    assert [s["id"] for s in apk["code_signals"]] == ["crypto-ecb-mode", "frida-detection"]
    assert apk["string_urls"][0]["url"] == "https://api.example.com/v1"
    assert apk["secret_indicators"][0]["preview"] == "API_KEY=********"
    assert apk["native_libraries"][0]["abi"] == "arm64-v8a"
    assert len(apk["findings"]) == 2
    assert len(apk["dex_headers"]) == 1


def test_apk_analyses_merge_by_package(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-APK", examiner="Examiner", title="APK Report"
    )
    # analysis artifact (with a finding duplicated across artifacts)
    analysis = _apk_analysis_payload()
    analysis["findings"].append(
        {
            "id": "test_keys",
            "severity": "high",
            "title": "Debug or test signing indicators detected",
            "details": {},
        }
    )
    _register_apk_artifact(
        case_dir,
        analysis,
        category="apk-analysis",
        source_command="apk analyze",
        name="analysis.json",
    )
    # permissions artifact for the same package (subset, must merge into the same card)
    _register_apk_artifact(
        case_dir,
        {
            "package": "com.example.app",
            "score": 19,
            "risks": [
                {"permission": "android.permission.READ_SMS", "severity": "high", "score": 10},
                {"permission": "android.permission.CAMERA", "severity": "medium", "score": 7},
            ],
        },
        category="apk-permissions",
        source_command="apk permissions",
        name="permissions.json",
    )
    # yara scan artifact for the same package
    _register_apk_artifact(
        case_dir,
        {
            "apk": "evidence/app.apk",
            "package": "com.example.app",
            "engine": "yara",
            "matches": [
                {"rule": "Android_Trojan", "namespace": "default", "tags": ["trojan"], "meta": {}}
            ],
        },
        category="apk-scan",
        source_command="apk scan",
        name="scan.json",
    )

    context = build_report_context(case_id=None, artifacts=[], case_dir=case_dir)
    analyses = context["apk_analyses"]
    assert len(analyses) == 1  # one card per package
    apk = analyses[0]
    assert [item["source_command"] for item in apk["artifacts"]] == [
        "apk analyze",
        "apk permissions",
        "apk scan",
    ]
    # findings merged and deduplicated across artifacts
    finding_ids = [item["id"] for item in apk["findings"]]
    assert finding_ids == ["debuggable", "allow_backup", "test_keys"]
    # richer analysis risk table wins over the standalone permissions artifact
    assert [(r["permission"], r["severity"]) for r in apk["permission_risk"]["risks"]] == [
        ("android.permission.READ_SMS", "high"),
        ("android.permission.RECORD_AUDIO", "high"),
    ]
    assert apk["scan_engine"] == "yara"
    assert apk["scan_matches"][0]["rule"] == "Android_Trojan"


def test_apk_analyses_skip_missing_and_invalid(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-APK", examiner="Examiner", title="APK Report"
    )
    broken = case_dir / "derived" / "broken.json"
    broken.parent.mkdir(parents=True, exist_ok=True)
    broken.write_text("{", encoding="utf-8")
    register_case_artifact(
        case_dir=case_dir, path=broken, category="apk-analysis", source_command="apk analyze"
    )
    missing = case_dir / "derived" / "missing.json"
    missing.write_text("{}", encoding="utf-8")
    register_case_artifact(
        case_dir=case_dir, path=missing, category="apk-analysis", source_command="apk analyze"
    )
    missing.unlink()

    context = build_report_context(case_id=None, artifacts=[], case_dir=case_dir)
    assert context["apk_analyses"] == []


def test_executive_report_renders_apk_tab(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-APK", examiner="Examiner", title="APK Report"
    )
    _register_apk_artifact(
        case_dir,
        _apk_analysis_payload(),
        category="apk-analysis",
        source_command="apk analyze",
        name="analysis.json",
    )
    context = build_report_context(case_id=None, artifacts=[], case_dir=case_dir)
    template_root = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"

    html = render_html_report(template_root / "executive_report.html", context)

    assert "APK Analysis" in html
    assert 'id="tab-btn-apk"' in html
    assert 'id="tab-apk"' in html
    assert "APK Analysis Results" in html
    assert "com.example.app" in html
    assert "ExampleApp" in html
    assert "v2.4.1" in html
    assert "Risk: high" in html
    assert "Debuggable: disabled" in html
    assert "AllowBackup: enabled" in html
    assert "min 23" in html
    assert "android.permission.READ_SMS" in html
    assert "CN=Android Debug" in html
    assert "Strict verification: warn" in html
    assert "Debug/test signing indicators detected" in html
    assert "Scanned files: 12" in html
    assert "ECB cryptography mode" in html
    assert "api.example.com/v1" in html
    assert "API_KEY=********" in html
    assert "libnative.so" in html
    assert "App is debuggable" in html
    assert "DEX headers inspected: 1" in html
    assert '"apk_analyses"' in html  # export payload carries the analyses


def test_executive_report_apk_tab_empty_state(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-APK-EMPTY", examiner="Examiner", title="No APK"
    )
    context = build_report_context(case_id=None, artifacts=[], case_dir=case_dir)
    template_root = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"

    html = render_html_report(template_root / "executive_report.html", context)

    assert "APK Analysis Results" in html
    assert "No APK analyses are registered" in html


def test_apk_tab_names_an_analysis_over_the_report_cap(tmp_path: pathlib.Path) -> None:
    """An analysis too large to parse is named, not reported as absent."""
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-APK-CAP", examiner="Examiner", title="APK cap"
    )
    payload = _apk_analysis_payload()
    payload["padding"] = "x" * (4 * 1024 * 1024 + 1024)
    _register_apk_artifact(
        case_dir,
        payload,
        category="apk-analysis",
        source_command="apk analyze",
        name="oversize_analysis.json",
    )

    context = build_report_context(case_id="CASE-APK-CAP", artifacts=[], case_dir=case_dir)
    html = _executive_html(context)

    assert context["apk_analyses"] == []
    assert context["apk_summary"]["skipped_count"] == 1
    assert "oversize_analysis.json" in context["apk_skipped"][0]["path"]
    assert "oversize_analysis.json" in html
    assert "larger than the 4 MiB report cap" in html
    assert "No APK analyses are registered" not in html


def test_apk_tab_names_an_unreadable_analysis(tmp_path: pathlib.Path) -> None:
    """A registered APK analysis that cannot be parsed is named with its reason."""
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-APK-BROKEN", examiner="Examiner", title="APK broken"
    )
    out = case_dir / "derived" / "broken_apk.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("{ not json", encoding="utf-8")
    register_case_artifact(
        case_dir=case_dir, path=out, category="apk-analysis", source_command="apk analyze"
    )

    context = build_report_context(case_id="CASE-APK-BROKEN", artifacts=[], case_dir=case_dir)
    html = _executive_html(context)

    assert context["apk_summary"]["skipped_count"] == 1
    assert "broken_apk.json" in html
    assert "could not be read" in html
    assert "No APK analyses are registered" not in html


def test_traffic_tab_names_an_unreadable_analysis(tmp_path: pathlib.Path) -> None:
    """A registered traffic analysis that cannot be parsed is named, not dropped."""
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-NET-BROKEN", examiner="Examiner", title="net broken"
    )
    out = case_dir / "derived" / "broken_network.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("{ not json", encoding="utf-8")
    register_case_artifact(
        case_dir=case_dir, path=out, category="network-analysis", source_command="network analyze"
    )

    context = build_report_context(case_id="CASE-NET-BROKEN", artifacts=[], case_dir=case_dir)
    html = _executive_html(context)

    assert context["traffic_summary"]["skipped_count"] == 1
    assert context["traffic_summary"]["analysis_count"] == 0
    assert "broken_network.json" in context["traffic_skipped"][0]["path"]
    assert "broken_network.json" in html
    assert "could not be read" in html
    assert "No network traffic analyses are registered" not in html


def _register_simple(case_dir: pathlib.Path, name: str, content: str) -> None:
    path = case_dir / "evidence" / name
    path.write_text(content, encoding="utf-8")
    register_case_artifact(
        case_dir=case_dir, path=path, category="apk-analyze", source_command="apk analyze"
    )


def test_build_comparison_context_diff_logic(tmp_path: pathlib.Path) -> None:
    left = tmp_path / "left"
    create_case_workspace(case_dir=left, case_id="CASE-L", examiner="Ann", title="Left Case")
    right = tmp_path / "right"
    create_case_workspace(case_dir=right, case_id="CASE-R", examiner="Bob", title="Right Case")

    _register_simple(left, "same.json", '{"x": 1}')
    _register_simple(left, "changed-l.json", '{"x": 2}')
    _register_simple(left, "only-l.json", '{"x": 3}')
    _register_simple(right, "same.json", '{"x": 1}')
    _register_simple(right, "changed-l.json", '{"x": 9}')

    ctx = build_comparison_context(
        left_case_dir=left, right_case_dir=right, left_label="Left Side", right_label="Right Side"
    )
    c = ctx["comparison"]
    assert c["enabled"] is True
    assert c["heading"] == "Comparing CASE-L vs CASE-R"
    assert c["left"]["label"] == "Left Side"
    assert c["right"]["label"] == "Right Side"
    assert c["left"]["case_id"] == "CASE-L"
    assert c["right"]["case_id"] == "CASE-R"

    # Rows are matched on the stored path: artifact ids restart in every case, so
    # matching on them pairs unrelated files.
    by_key = {row["key"]: row for row in c["artifact_diff"]}
    same_key = str(pathlib.Path("evidence") / "same.json")
    changed_key = str(pathlib.Path("evidence") / "changed-l.json")
    only_left_key = str(pathlib.Path("evidence") / "only-l.json")
    assert by_key[same_key]["status"] == "same"
    assert by_key[same_key]["changes"] == []
    assert by_key[changed_key]["status"] == "changed"
    assert "recorded_sha256" in by_key[changed_key]["changes"]
    assert by_key[only_left_key]["status"] == "left-only"
    assert by_key[only_left_key]["right"]["path"] is None

    assert c["summary"] == {
        "left_total": 3,
        "right_total": 2,
        "common": 1,
        "changed": 1,
        "left_only": 1,
        "right_only": 0,
    }
    assert any(
        m["key"] == "total_artifact_count" and m["status"] == "changed" for m in c["metrics"]
    )
    assert all(m["delta"] is not None for m in c["metrics"])
    assert any(row["status"] == "changed" for row in c["integrity"])
    assert any(row["label"] == "apk-analyze" for row in c["categories"])
    # Left case remains the primary context for the normal tabs.
    assert ctx["case_id"] == "CASE-L"
    assert ctx["case_title"] == "CASE-L vs CASE-R"


def test_build_comparison_context_right_only_and_identical(tmp_path: pathlib.Path) -> None:
    left = tmp_path / "left"
    create_case_workspace(case_dir=left, case_id="CASE-L", examiner="Ann", title="Left")
    right = tmp_path / "right"
    create_case_workspace(case_dir=right, case_id="CASE-R", examiner="Bob", title="Right")
    _register_simple(left, "same.json", '{"x": 1}')
    _register_simple(right, "same.json", '{"x": 1}')
    _register_simple(right, "only-r.json", '{"x": 4}')

    c = build_comparison_context(left_case_dir=left, right_case_dir=right)["comparison"]
    by_key = {row["key"]: row for row in c["artifact_diff"]}
    assert by_key[str(pathlib.Path("evidence") / "same.json")]["status"] == "same"
    only_right_key = str(pathlib.Path("evidence") / "only-r.json")
    assert by_key[only_right_key]["status"] == "right-only"
    assert by_key[only_right_key]["left"]["path"] is None
    assert c["summary"]["right_only"] == 1
    assert c["summary"]["common"] == 1

    identical = build_comparison_context(left_case_dir=left, right_case_dir=left)["comparison"]
    assert identical["summary"]["common"] == 1
    assert identical["summary"]["changed"] == 0
    assert identical["summary"]["left_only"] == 0
    assert identical["summary"]["right_only"] == 0
    assert all(row["status"] == "same" for row in identical["artifact_diff"])


def test_comparison_report_renders(tmp_path: pathlib.Path) -> None:
    left = tmp_path / "left"
    create_case_workspace(case_dir=left, case_id="CASE-L", examiner="Ann", title="Left Case")
    right = tmp_path / "right"
    create_case_workspace(case_dir=right, case_id="CASE-R", examiner="Bob", title="Right Case")
    _register_simple(left, "same.json", '{"x": 1}')
    _register_simple(left, "changed-l.json", '{"x": 2}')
    _register_simple(left, "only-l.json", '{"x": 3}')
    _register_simple(right, "same.json", '{"x": 1}')
    _register_simple(right, "changed-l.json", '{"x": 9}')

    ctx = build_comparison_context(
        left_case_dir=left, right_case_dir=right, left_label="Left Side", right_label="Right Side"
    )
    template_root = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(template_root / "executive_report.html", ctx)

    assert 'id="tab-btn-compare"' in html
    assert 'id="tab-compare"' in html
    assert 'id="comparison-banner"' in html
    assert "setComparisonView" in html
    assert "Comparing CASE-L vs CASE-R" in html
    assert "Left Side" in html
    assert "Right Side" in html
    assert 'class="badge compare-status-left-only"' in html
    assert 'class="badge compare-status-same"' in html
    assert 'class="badge compare-status-changed"' in html
    assert "Only in Left Side: 1" in html
    assert 'class="compare-row compare-left-only"' in html
    assert 'class="compare-row compare-changed"' in html
    assert 'class="change-chip"' in html
    assert "recorded sha256" in html  # change-chip label for the changed field
    # Overview is not the active tab in comparison mode; compare is.
    assert 'class="tab-content active" id="tab-compare"' in html
    assert 'class="tab-content" id="tab-overview"' in html

    prepared = _prepare_context(ctx)
    export = prepared["report_export_data"]
    assert export["comparison"]["enabled"] is True
    assert export["comparison"]["summary"]["left_only"] == 1
    assert export["comparison"]["summary"]["changed"] == 1


def test_comparison_report_empty_state(tmp_path: pathlib.Path) -> None:
    left = tmp_path / "left"
    create_case_workspace(case_dir=left, case_id="CASE-L", examiner="Ann", title="Left")
    right = tmp_path / "right"
    create_case_workspace(case_dir=right, case_id="CASE-R", examiner="Bob", title="Right")

    ctx = build_comparison_context(left_case_dir=left, right_case_dir=right)
    template_root = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(template_root / "executive_report.html", ctx)

    assert "No differences — both cases share identical evidence inventories." in html
    assert 'id="tab-btn-compare"' in html
    assert "CASE-L vs CASE-R" in html

    prepared = _prepare_context(ctx)
    assert prepared["report_export_data"]["comparison"]["enabled"] is True
    assert prepared["report_export_data"]["comparison"]["summary"]["left_total"] == 0


def test_single_report_has_no_comparison_tab(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="CASE-SINGLE", examiner="E", title="Single")
    _register_simple(case_dir, "a.json", '{"x": 1}')
    context = build_report_context(case_id=None, artifacts=[], case_dir=case_dir)
    template_root = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"

    html = render_html_report(template_root / "executive_report.html", context)
    assert 'id="tab-btn-compare"' not in html
    assert 'id="tab-compare"' not in html
    assert 'id="comparison-banner"' not in html
    assert 'class="tab-content active" id="tab-overview"' in html

    prepared = _prepare_context(context)
    assert "comparison" not in prepared["report_export_data"]


def test_executive_report_annotation_system_renders() -> None:
    """Annotation buttons, editor, and localStorage wiring are present in the report."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-ANNOT",
            "case_title": "Annotated Case",
            "generated_at": "now",
            "artifacts": [],
            "evidence_inventory": [],
            "integrity": {},
            "report_metrics": {},
        },
    )

    # Report-scoped storage: the footer carries the case id as the annotation scope.
    assert 'data-annotation-scope="CASE-ANNOT"' in html
    # Annotation functions are wired in.
    assert "function initAnnotations()" in html
    assert "function annotationStorageKey()" in html
    assert "function loadAnnotations()" in html
    assert "function saveAnnotations(annotations)" in html
    assert "function openAnnotationEditor(card, key)" in html
    assert "function renderAnnotationNote(card, key, annotation, annotations)" in html
    assert "dfs-report-annotations:" in html
    assert "localStorage.getItem(annotationStorageKey())" in html
    assert "localStorage.setItem(annotationStorageKey()" in html
    # Editor markup pieces.
    assert "annotation-input" in html
    assert "annotation-save" in html
    assert "annotation-delete" in html
    # Cards are positioned so the absolute button/popover anchor correctly.
    assert ".card {\n    position: relative;" in html
    # Styling for the button, note, and popover.
    assert ".annotation-btn" in html
    assert ".annotation-note" in html
    assert ".annotation-popover" in html
    # Interactive controls are hidden in print/PDF output.
    assert ".annotation-btn, .annotation-popover { display: none !important; }" in html


def test_executive_report_annotation_scope_falls_back_to_content_hash() -> None:
    """Without a case id, annotations scope to the report content hash."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    raw = {
        "case_title": "Standalone",
        "generated_at": "now",
        "artifacts": [],
        "evidence_inventory": [],
        "integrity": {},
        "report_metrics": {},
    }
    expected_scope = str(_prepare_context(dict(raw))["report_content_hash_short"])
    html = render_html_report(base / "executive_report.html", raw)
    assert 'data-annotation-scope="' + expected_scope + '"' in html


def test_executive_report_annotation_button_skips_export_card() -> None:
    """The export/metrics card must not get an annotation button (JS guard present)."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-ANNOT",
            "case_title": "Annotated Case",
            "generated_at": "now",
            "artifacts": [],
            "evidence_inventory": [],
            "integrity": {},
            "report_metrics": {},
        },
    )
    # The JS skips cards hosting the export actions.
    assert "card.querySelector('.report-actions')) return;" in html
    # Keys derive from the active tab + heading slug.
    assert "tab.id.replace(/^tab-/, '')" in html


def test_technical_report_annotation_system_renders() -> None:
    """Annotation buttons, editor, and localStorage wiring are present in the technical report."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "technical_report.html",
        {
            "case_id": "CASE-ANNOT",
            "case_title": "Annotated Case",
            "generated_at": "now",
            "artifacts": [],
            "evidence_inventory": [],
            "integrity": {},
            "report_metrics": {},
        },
    )

    # Report-scoped storage: the footer carries the case id as the annotation scope.
    assert 'id="report-footer" data-annotation-scope="CASE-ANNOT"' in html
    # Annotation functions are wired in and initialized (no initTheme in this template).
    assert "function initAnnotations()" in html
    assert "function annotationStorageKey()" in html
    assert "function loadAnnotations()" in html
    assert "function saveAnnotations(annotations)" in html
    assert "function openAnnotationEditor(card, key)" in html
    assert "function renderAnnotationNote(card, key, annotation, annotations)" in html
    assert "dfs-report-annotations:" in html
    assert "localStorage.getItem(annotationStorageKey())" in html
    assert "localStorage.setItem(annotationStorageKey()" in html
    assert "\n    initAnnotations();" in html
    # Editor markup pieces.
    assert "annotation-input" in html
    assert "annotation-save" in html
    assert "annotation-delete" in html
    # Keys derive from the active tab + heading slug.
    assert "tab.id.replace(/^tab-/, '')" in html


def test_technical_report_annotation_scope_falls_back_to_content_hash() -> None:
    """Without a case id, annotations scope to the report content hash."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    raw = {
        "case_title": "Standalone",
        "generated_at": "now",
        "artifacts": [],
        "evidence_inventory": [],
        "integrity": {},
        "report_metrics": {},
    }
    expected_scope = str(_prepare_context(dict(raw))["report_content_hash_short"])
    html = render_html_report(base / "technical_report.html", raw)
    assert 'data-annotation-scope="' + expected_scope + '"' in html


def test_executive_report_ai_summary_system_renders() -> None:
    """The AI summary card, settings dialog, and wiring are present in the report."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-AI",
            "case_title": "AI Case",
            "generated_at": "now",
            "artifacts": [],
            "evidence_inventory": [],
            "integrity": {},
            "report_metrics": {},
        },
    )

    # Card markup with generate/regenerate/settings controls and a status region.
    assert 'id="ai-summary-card"' in html
    assert "AI-Generated Executive Summary" in html
    assert 'id="ai-summary-status"' in html
    assert 'id="ai-summary-generate"' in html
    assert 'id="ai-summary-regenerate"' in html
    assert 'id="ai-summary-settings"' in html
    # Settings dialog with endpoint/model/key fields.
    assert 'id="ai-dialog"' in html
    assert "ai-config-endpoint" in html
    assert "ai-config-model" in html
    assert "ai-config-key" in html
    # Core JS functions are wired in.
    for fn in (
        "function generateReportSummary()",
        "function buildSummaryPrompt()",
        "function buildSummaryContext()",
        "function dfsLLMConfig()",
        "function saveLLMConfig(config)",
        "function renderSummaryText(text)",
        "function openSummarySettings()",
        "function closeSummarySettings()",
        "function saveSummarySettings()",
        "function initSummaryCard()",
    ):
        assert fn in html
    # Config is stored under a localStorage key and calls the chat-completions endpoint.
    assert "dfs-report-llm-config" in html
    assert "/chat/completions" in html
    assert "https://api.openai.com/v1" in html
    # The card is initialized on load.
    assert "initSummaryCard();" in html


def test_executive_report_ai_summary_no_key_opens_settings() -> None:
    """Without a configured API key, Generate opens the settings dialog instead of calling out."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-AI",
            "case_title": "AI Case",
            "generated_at": "now",
            "artifacts": [],
            "evidence_inventory": [],
            "integrity": {},
            "report_metrics": {},
        },
    )
    # The guard checks the stored key before fetching.
    assert "if (!config.apiKey) {" in html
    assert "openSummarySettings();" in html
    # The status region explains the disabled state.
    assert "AI summaries are not configured. Open Settings to enable." in html


def test_executive_report_ai_summary_error_handling_and_print_rules() -> None:
    """API errors surface inline + via toast, and interactive controls are print-hidden."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-AI",
            "case_title": "AI Case",
            "generated_at": "now",
            "artifacts": [],
            "evidence_inventory": [],
            "integrity": {},
            "report_metrics": {},
        },
    )
    # HTTP / empty-response failures are caught and shown inline + as a toast.
    assert "throw new Error('provider returned HTTP '" in html
    assert "throw new Error('provider returned an empty response')" in html
    assert "showToast('Unable to generate AI summary.', 'error')" in html
    assert "Summary generation failed: " in html
    # Summary text is rendered safely via textContent (no HTML injection).
    assert r"li.textContent = line.replace(/^[-•*]\s+/, '');" in html
    # Print output keeps the summary but hides the controls and dialog.
    assert ".ai-summary-actions, .ai-dialog-backdrop { display: none !important; }" in html
    # The dialog backdrop has an explicit hidden rule so the hidden attribute wins.
    assert ".ai-dialog-backdrop[hidden]" in html
    # The card gets an annotation button like other sections (consistency with annotations).
    assert 'id="ai-summary-card"' in html


def test_technical_report_ai_summary_system_renders() -> None:
    """The technical report carries the AI summary card, dialog, export payload, and wiring."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "technical_report.html",
        {
            "case_id": "CASE-AI",
            "case_title": "AI Case",
            "generated_at": "now",
            "artifacts": [],
            "evidence_inventory": [],
            "integrity": {},
            "report_metrics": {},
        },
    )

    # Card markup with generate/regenerate/settings controls and a status region.
    assert 'id="ai-summary-card"' in html
    assert "AI-Generated Technical Summary" in html
    assert 'id="ai-summary-status"' in html
    assert 'id="ai-summary-generate"' in html
    assert 'id="ai-summary-regenerate"' in html
    assert 'id="ai-summary-settings"' in html
    # Settings dialog with endpoint/model/key fields.
    assert 'id="ai-dialog"' in html
    assert "ai-config-endpoint" in html
    assert "ai-config-model" in html
    assert "ai-config-key" in html
    # Core JS functions are wired in.
    for fn in (
        "function generateReportSummary()",
        "function buildSummaryPrompt()",
        "function buildSummaryContext()",
        "function dfsLLMConfig()",
        "function saveLLMConfig(config)",
        "function renderSummaryText(text)",
        "function openSummarySettings()",
        "function closeSummarySettings()",
        "function saveSummarySettings()",
        "function initSummaryCard()",
        "function showToast(message, type)",
    ):
        assert fn in html
    # Config is stored under a localStorage key and calls the chat-completions endpoint.
    assert "dfs-report-llm-config" in html
    assert "/chat/completions" in html
    assert "https://api.openai.com/v1" in html
    # The export payload the prompt builder reads is emitted with real case data.
    assert "const REPORT_EXPORT_DATA =" in html
    assert '"case_id": "CASE-AI"' in html
    # Both inits run on load.
    assert "initAnnotations();" in html
    assert "initSummaryCard();" in html


def test_technical_report_ai_summary_no_key_opens_settings() -> None:
    """Without a configured API key, Generate opens the settings dialog instead of calling out."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "technical_report.html",
        {
            "case_id": "CASE-AI",
            "case_title": "AI Case",
            "generated_at": "now",
            "artifacts": [],
            "evidence_inventory": [],
            "integrity": {},
            "report_metrics": {},
        },
    )
    assert "if (!config.apiKey) {" in html
    assert "openSummarySettings();" in html
    assert "AI summaries are not configured. Open Settings to enable." in html


def test_technical_report_ai_summary_error_handling_and_print_rules() -> None:
    """API errors surface inline + via toast, and interactive controls are print-hidden."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "technical_report.html",
        {
            "case_id": "CASE-AI",
            "case_title": "AI Case",
            "generated_at": "now",
            "artifacts": [],
            "evidence_inventory": [],
            "integrity": {},
            "report_metrics": {},
        },
    )
    # HTTP / empty-response failures are caught and shown inline + as a toast.
    assert "throw new Error('provider returned HTTP '" in html
    assert "throw new Error('provider returned an empty response')" in html
    assert "showToast('Unable to generate AI summary.', 'error')" in html
    assert "Summary generation failed: " in html
    # Summary text is rendered safely via textContent (no HTML injection).
    assert r"li.textContent = line.replace(/^[-•*]\s+/, '');" in html
    # Print output keeps the summary but hides the controls and dialog.
    assert ".ai-summary-actions, .ai-dialog-backdrop { display: none !important; }" in html
    # The dialog backdrop has an explicit hidden rule so the hidden attribute wins.
    assert ".ai-dialog-backdrop[hidden]" in html


def test_technical_report_export_bar_renders() -> None:
    """The technical report carries the PDF/JSON/Copy export bar and its wiring."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "technical_report.html",
        {
            "case_id": "CASE-TECH-EXPORT",
            "case_title": "Technical Export",
            "generated_at": "now",
            "artifacts": [],
            "evidence_inventory": [],
            "integrity": {},
            "report_metrics": {},
        },
    )

    # Action bar markup with all three export controls.
    assert 'class="report-actions" aria-label="Report export actions"' in html
    assert "Export Technical Report" in html
    assert "onclick=\"exportReport('pdf')\"" in html
    assert "onclick=\"exportReport('json')\"" in html
    assert 'onclick="copyReportJson()"' in html
    assert 'class="btn btn-export-json"' in html
    assert 'class="btn btn-export-copy"' in html
    assert "Save as PDF" in html
    assert "Download JSON" in html
    assert "Copy as JSON" in html
    # Core JS functions and the case-scoped download filename are wired in.
    for fn in (
        "function setExportBusy(button, busy)",
        "function exportReport(format)",
        "function copyReportJson()",
    ):
        assert fn in html
    assert "const REPORT_EXPORT_FILENAME =" in html
    assert "CASE-TECH-EXPORT_report.json" in html
    assert "link.download = REPORT_EXPORT_FILENAME" in html
    assert "window.print();" in html
    assert "application/json" in html


def test_technical_report_export_bar_copy_fallback_and_print_rules() -> None:
    """Clipboard copies degrade to a textarea fallback and the bar is print-hidden."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "technical_report.html",
        {
            "case_id": "CASE-TECH-COPY",
            "report_metrics": {},
        },
    )

    assert "navigator.clipboard && navigator.clipboard.writeText" in html
    assert "document.execCommand('copy')" in html
    assert "JSON report copied to clipboard." in html
    assert "Unable to copy JSON report. Use Download JSON instead." in html
    assert "Unable to download JSON report." in html
    # Print/PDF output hides the action bar via the shared stylesheet.
    assert ".theme-toggle, .tabs-nav, .report-actions, .toast { display: none !important; }" in html
    # The annotation JS skips the export card so it never gets a pencil button.
    assert "card.querySelector('.report-actions')) return;" in html


def test_executive_report_csv_export_renders() -> None:
    """The executive report carries per-table CSV buttons and the CSV machinery."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    empty_traffic = {
        "artifact_id": "artifact-0002",
        "category_label": "Network Analysis",
        "source_command": "network analyze",
        "metrics": {
            "total_packets": 10,
            "request_count": 2,
            "response_count": 1,
            "host_count": 1,
            "dns_query_count": 0,
            "tls_server_name_count": 0,
            "connection_edge_count": 0,
            "endpoint_count": 0,
            "protocol_count": 0,
            "parameter_key_count": 0,
        },
        "http": {"requests": [], "responses": [], "request_count": 2, "response_count": 1},
        "tls": {"server_names": [], "server_name_count": 0, "alpn": []},
        "dns": {"top_domains": [], "top_answers": [], "query_count": 0},
        "connections": {"edges": [], "edge_count": 0},
        "protocols": [],
    }
    html = render_html_report(
        base / "executive_report.html",
        {
            "case_id": "CASE-CSV",
            "case_title": "CSV Case",
            "generated_at": "now",
            "artifacts": [{"id": "a1", "severity": "high", "title": "T", "details": {"k": "v"}}],
            "evidence_inventory": [
                {
                    "artifact_id": "artifact-0001",
                    "category": "extract-sms",
                    "status": "verified",
                    "sha256": "ab" * 32,
                    "path": "evidence/sms.json",
                }
            ],
            "traffic_analyses": [empty_traffic],
            "integrity": {},
            "report_metrics": {},
        },
    )

    # One Download CSV button per target table, each tagged for its dataset.
    assert html.count('class="btn btn-csv"') == 3
    assert 'data-csv-table="evidence-inventory"' in html
    assert 'data-csv-table="findings"' in html
    assert 'data-csv-table="network-traffic"' in html
    assert "downloadCsv('evidence-inventory')" in html
    assert "downloadCsv('findings')" in html
    assert "downloadCsv('network-traffic')" in html
    # The CSV module is wired: escaping, document assembly, row builders, download.
    for fn in (
        "function csvCell(value)",
        "function csvDocument(rows)",
        "function buildEvidenceInventoryCsvRows()",
        "function buildFindingsCsvRows()",
        "function buildNetworkTrafficCsvRows()",
        "function buildCsvRows(table)",
        "function downloadCsv(table)",
    ):
        assert fn in html
    # Case-scoped filename basename and CSV MIME type are emitted.
    assert "const REPORT_EXPORT_BASENAME =" in html
    assert '"CASE-CSV"' in html
    assert "text/csv;charset=utf-8" in html
    # Data comes from the same payload the JSON export uses.
    assert '"evidence_inventory"' in html
    assert '"traffic_analyses"' in html


def test_executive_report_csv_export_print_rules_and_escaping() -> None:
    """CSV buttons are print-hidden and cell values are RFC 4180-escaped."""
    base = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    html = render_html_report(
        base / "executive_report.html",
        {"case_id": "CASE-CSV2", "report_metrics": {}},
    )

    # Print output hides the CSV action bars via the shared stylesheet.
    assert ".csv-actions { display: none !important; }" in html
    # RFC 4180 quoting: quotes doubled, values with commas/quotes/newlines wrapped,
    # arrays joined with '; ', nulls emptied, and a UTF-8 BOM for Excel.
    assert r'return /[",\r\n]/.test(text)' in html
    assert 'text.replace(/"/g, \'""\')' in html
    assert "value.map((item)" in html
    assert "join('; ')" in html
    assert "'\\ufeff' + lines.join('\\r\\n')" in html
    # The CSV bar renders only from client data, no network calls.
    assert "fetch(" not in html.split("function csvCell")[1].split("function copyReportJson")[0]


# --- Scan F-16: the rollup must describe the case, not the page it renders ---


def _register_numbered_traffic_analysis(case_dir: pathlib.Path, index: int, payload: dict) -> None:
    """Register one traffic analysis under its own file name.

    The shared helper writes the same path each time, which the store refuses as
    a duplicate; this one keeps six analyses six analyses.
    """
    import json

    out = case_dir / "derived" / f"network_analysis_{index}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload), encoding="utf-8")
    register_case_artifact(
        case_dir=case_dir,
        path=out,
        category="network-analysis",
        source_command="network analyze",
        input_paths=[f"evidence/capture_{index}.pcap"],
    )


def _executive_html(context: dict) -> str:
    template_root = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    return render_html_report(template_root / "executive_report.html", context)


def test_the_traffic_rollup_counts_every_analysis_not_the_shown_page(
    tmp_path: pathlib.Path,
) -> None:
    """Six analyses must report six, and sum six.

    The rollup was computed after ``analyses[:5]``, so a twenty-capture case
    reported ``analysis_count: 5`` and totals for five of them under keys that
    read as case-wide, with no truncation flag beside them (scan F-16).
    """
    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="CASE-SLICE", examiner="ex", title="t")
    for index in range(6):
        _register_numbered_traffic_analysis(case_dir, index, _traffic_analysis_payload())

    context = build_report_context(case_id="CASE-SLICE", artifacts=[], case_dir=case_dir)
    summary = context["traffic_summary"]

    assert len(context["traffic_analyses"]) == 5, "the page still stops at the display cap"
    assert summary["analysis_count"] == 6, "the count describes the page, not the case"
    assert summary["request_count"] == 72, "the sum describes the page, not the case"
    assert summary["total_packets"] == 6 * 4821
    assert summary["analysis_shown"] == 5
    assert summary["analysis_hidden_count"] == 1
    assert summary["analyses_truncated"] is True


def test_the_report_says_where_the_traffic_cards_stop(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="CASE-SLICE", examiner="ex", title="t")
    for index in range(6):
        _register_numbered_traffic_analysis(case_dir, index, _traffic_analysis_payload())

    context = build_report_context(case_id="CASE-SLICE", artifacts=[], case_dir=case_dir)

    assert "showing 5 of 6 analyses" in _executive_html(context)


def test_a_case_under_the_cap_says_nothing_about_a_cap(tmp_path: pathlib.Path) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="CASE-ONE", examiner="ex", title="t")
    _register_numbered_traffic_analysis(case_dir, 0, _traffic_analysis_payload())

    context = build_report_context(case_id="CASE-ONE", artifacts=[], case_dir=case_dir)

    assert "beyond the display cap" not in _executive_html(context)


def test_the_apk_rollup_counts_every_package_not_the_shown_page(
    tmp_path: pathlib.Path,
) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="CASE-APK-SLICE", examiner="ex", title="t")
    for index in range(6):
        payload = _apk_analysis_payload()
        # The rollup keys on the payload's top-level package, not the manifest.
        payload["package"] = f"com.example.app{index}"
        payload["manifest"]["package"] = f"com.example.app{index}"
        _register_apk_artifact(
            case_dir,
            payload,
            category="apk-analysis",
            source_command="apk analyze",
            name=f"analysis_{index}.json",
        )

    context = build_report_context(case_id="CASE-APK-SLICE", artifacts=[], case_dir=case_dir)
    summary = context["apk_summary"]

    assert len(context["apk_analyses"]) == 5
    assert summary["package_count"] == 6
    assert summary["package_shown"] == 5
    assert summary["package_hidden_count"] == 1
    assert summary["packages_truncated"] is True
    assert "showing 5 of 6 packages" in _executive_html(context)


def test_a_failed_analysis_beyond_the_cap_reaches_the_acquisition_section(
    tmp_path: pathlib.Path,
) -> None:
    """A cap on the page must not cap the "sources we could not read" list.

    ``summarize_acquisition`` was handed the sliced list, so a capture that
    failed to parse sat outside the acquisition section whenever five healthier
    analyses sorted above it (scan F-16).
    """
    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="CASE-FAILED", examiner="ex", title="t")
    for index in range(6):
        _register_numbered_traffic_analysis(
            case_dir,
            index,
            {
                "status": "failed",
                "error": "capture truncated",
                "input_path": f"evidence/capture_{index}.pcap",
            },
        )

    context = build_report_context(case_id="CASE-FAILED", artifacts=[], case_dir=case_dir)
    acquisition = context["acquisition"]

    assert acquisition["failed_total"] == 6, "the acquisition count stopped at the display cap"
    sources = " ".join(str(failure["source"]) for failure in acquisition["failures"])
    for index in range(6):
        assert f"capture_{index}.pcap" in sources


# --- The CSV export must carry the analyses the page does not render ---


def _technical_html(context: dict) -> str:
    template_root = pathlib.Path(__file__).resolve().parents[2] / "dfs" / "templates"
    return render_html_report(template_root / "technical_report.html", context)


def test_the_traffic_csv_export_carries_every_analysis(tmp_path: pathlib.Path) -> None:
    """The export payload is the dataset; the five cards are only the page.

    ``report_export_data`` was built from ``prepared["traffic_analyses"]``, the
    list already sliced to the display cap, so the CSV a report offers
    serialised five analyses while the case held six.
    """
    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="CASE-CSV", examiner="ex", title="t")
    for index in range(6):
        _register_numbered_traffic_analysis(case_dir, index, _traffic_analysis_payload())

    context = build_report_context(case_id="CASE-CSV", artifacts=[], case_dir=case_dir)
    export = _prepare_context(context)["report_export_data"]

    assert len(export["traffic_analyses"]) == 6, (
        "the CSV export still stops at the five cards the page renders"
    )


def test_the_technical_report_lists_and_exports_every_traffic_analysis(
    tmp_path: pathlib.Path,
) -> None:
    """The technical report could not download its traffic analyses at all.

    Its CSV builder was dispatched for ``network-traffic`` but no button called
    it, and the rows it reads were capped anyway. The page now lists every
    analysis and offers them as CSV.
    """
    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="CASE-CSV-TECH", examiner="ex", title="t")
    for index in range(6):
        _register_numbered_traffic_analysis(case_dir, index, _traffic_analysis_payload())

    context = build_report_context(case_id="CASE-CSV-TECH", artifacts=[], case_dir=case_dir)
    html = _technical_html(context)

    assert 'data-csv-table="network-traffic"' in html
    assert "Network Traffic Analyses (6)" in html
    assert html.count('class="traffic-analysis-row"') == 6, (
        "the technical page lists only the display-capped analyses"
    )


def test_the_traffic_csv_export_names_a_capture_that_failed_to_parse(
    tmp_path: pathlib.Path,
) -> None:
    """A failed parse is an outcome, so the CSV row must state it, not look empty."""
    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="CASE-CSV-FAIL", examiner="ex", title="t")
    _register_numbered_traffic_analysis(
        case_dir, 0, {"status": "failed", "error": "capture truncated"}
    )

    context = build_report_context(case_id="CASE-CSV-FAIL", artifacts=[], case_dir=case_dir)
    html = _technical_html(context)

    assert "status: analysis.status" in html
    assert "error: analysis.error" in html


# --- The APK CSV export must carry the packages the page does not render ---


def _register_six_apk_packages(case_dir: pathlib.Path) -> None:
    """Six distinct packages, so the merge keeps six cards rather than one."""
    for index in range(6):
        payload = _apk_analysis_payload()
        payload["package"] = f"com.example.app{index}"
        payload["manifest"]["package"] = f"com.example.app{index}"
        _register_apk_artifact(
            case_dir,
            payload,
            category="apk-analysis",
            source_command="apk analyze",
            name=f"analysis_{index}.json",
        )


def test_the_apk_csv_export_carries_every_package(tmp_path: pathlib.Path) -> None:
    """The APK section had no export at all, so a six-package case hid one.

    The cards stop at five and say so; the export payload carried the same five
    and offered no CSV, so the sixth package's figures were counted nowhere a
    reader could reach.
    """
    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="CASE-APK-CSV", examiner="ex", title="t")
    _register_six_apk_packages(case_dir)

    context = build_report_context(case_id="CASE-APK-CSV", artifacts=[], case_dir=case_dir)
    rows = _prepare_context(context)["report_export_data"]["apk_analysis_rows"]

    assert sorted(row["package"] for row in rows) == [
        f"com.example.app{index}" for index in range(6)
    ]


def test_the_apk_csv_row_carries_the_figures_the_cards_show(tmp_path: pathlib.Path) -> None:
    """A CSV row is the card, flattened: scores, manifest flags and the verdict."""
    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="CASE-APK-ROW", examiner="ex", title="t")
    _register_apk_artifact(
        case_dir,
        _apk_analysis_payload(),
        category="apk-analysis",
        source_command="apk analyze",
        name="analysis.json",
    )

    context = build_report_context(case_id="CASE-APK-ROW", artifacts=[], case_dir=case_dir)
    row = _prepare_context(context)["report_export_data"]["apk_analysis_rows"][0]

    assert row["package"] == "com.example.app"
    assert row["risk_level"] == "high"
    assert row["risk_score"] == 64
    assert row["permission_score"] == 19
    assert row["exported_components"] == 2
    assert row["debuggable"] is False
    assert row["allow_backup"] is True
    assert row["cleartext_traffic"] is True
    assert row["strict_verification"] == "warn"
    assert row["findings"] == 2


def test_the_technical_report_lists_and_exports_every_apk_package(
    tmp_path: pathlib.Path,
) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(case_dir=case_dir, case_id="CASE-APK-TECH", examiner="ex", title="t")
    _register_six_apk_packages(case_dir)

    context = build_report_context(case_id="CASE-APK-TECH", artifacts=[], case_dir=case_dir)
    html = _technical_html(context)

    assert 'data-csv-table="apk-analyses"' in html
    assert "APK Analyses (6)" in html
    assert html.count('class="apk-analysis-row"') == 6, (
        "the technical page lists only the display-capped packages"
    )
