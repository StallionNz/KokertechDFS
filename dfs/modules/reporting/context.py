from __future__ import annotations

import json
import pathlib
import re
import time
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from dfs.core._case_models import CaseManifest
from dfs.core._case_runtime import _runtime_session_logs_tail, _runtime_session_summary_payload
from dfs.core.acquisition import summarize_acquisition
from dfs.core.case import (
    case_evidence_inventory,
    case_integrity_report,
    load_case_manifest,
    summarize_case_manifest,
)
from dfs.modules.reporting._context_sections import build_highlights, build_report_sections
from dfs.modules.reporting._evidence_summaries import summarize_evidence_inventory
from dfs.modules.reporting.pdf_report import pdf_backend_status
from dfs.modules.security.owasp import mastg_summary


def render_integrity_text(report: dict[str, Any]) -> str:
    """Render a case-integrity payload as the plain-text report both surfaces print.

    One renderer, because the TUI kept its own copy: it stopped at three verdicts
    the CLI prints — external artifacts, the audit trail and the case record — so
    a broken trail read as clean there, and it indexed the summary directly, so a
    payload without a key raised instead of printing what it had.

    Raises:
        ValueError: The payload has no summary block to print. An absent summary
            is a malformed report, not a case with zero artifacts.
    """
    summary = report.get("summary")
    if not isinstance(summary, dict):
        raise ValueError("Integrity report summary is malformed")
    chain = report.get("custody_chain")
    custody_chain = chain if isinstance(chain, dict) else {}
    verification_obj = custody_chain.get("verification")
    verification = verification_obj if isinstance(verification_obj, dict) else {}
    lines = [
        f"Case integrity report: {report.get('case_id') or 'unknown'}",
        f"Examiner: {report.get('examiner') or 'unknown'}",
        f"Verified at: {report.get('verified_at_utc') or 'unknown'}",
        "",
        "Summary:",
        f"- Artifacts: {summary.get('artifact_count', 0)}",
        f"- Verified: {summary.get('verified_count', 0)}",
        f"- Modified: {summary.get('modified_count', 0)}",
        f"- Missing: {summary.get('missing_count', 0)}",
        f"- Unreadable: {summary.get('unreadable_count', 0)}",
        f"- Unsupported: {summary.get('unsupported_count', 0)}",
        f"- External (outside the case): {summary.get('external_count', 0)}",
        f"- Custody chain: {summary.get('custody_chain_status', 'unknown')}",
        f"- Audit trail: {summary.get('event_chain_status', 'unknown')}",
        f"- Case record: {summary.get('case_record_status', 'unknown')}",
        "",
        "Custody chain:",
        f"- Entries: {custody_chain.get('entry_count', 0)}",
        f"- Chain head: {custody_chain.get('chain_head_sha256') or 'n/a'}",
        f"- Verification: {verification.get('status', 'unknown')}",
        "",
        f"Advisory: {report.get('advisory') or 'none'}",
    ]
    return "\n".join(lines) + "\n"


def _top_level_row_count(value: Any) -> int:
    if isinstance(value, list):
        return len(value)
    if isinstance(value, dict):
        # A single result dict counts as 1 finding, not N keys.
        return 1
    return 0


def _normalize_artifacts(value: Any) -> list[dict[str, Any]]:
    """Coerce *value* into a list of artifact dicts for the template.

    The exploit/reporting actions may return artifacts as:
    - a list of dicts (ideal)
    - a single dict (one finding)
    - a nested dict under ``data`` or ``findings``
    - None
    """
    if isinstance(value, list):
        return [a for a in value if isinstance(a, dict)]
    if isinstance(value, dict):
        # If the dict itself looks like a finding, wrap it.
        if any(k in value for k in ("id", "title", "severity", "details")):
            return [value]
        # Try common nested keys.
        for key in ("findings", "artifacts", "items", "results"):
            nested = value.get(key)
            if isinstance(nested, list):
                return [a for a in nested if isinstance(a, dict)]
        # Fall back: treat the dict as a single opaque finding.
        return [{"id": "result", "title": "Action Result", "details": value}]
    return []


def build_report_context(
    *,
    case_id: str | None,
    artifacts: Any,
    case_dir: pathlib.Path | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    generated = generated_at or time.strftime("%Y-%m-%d %H:%M:%S %z")
    manifest = load_case_manifest(case_dir) if case_dir else None
    resolved_case_id = case_id or (manifest.case_id if manifest else "CASE")
    # One manifest load serves the summary, the inventory and the integrity
    # report. Each of them used to re-read the store, so generating a report for
    # a 2,000-artifact case decoded the same rows four times (PERF-2).
    case_artifacts = manifest.artifacts if manifest is not None else None
    case_summary = (
        summarize_case_manifest(case_dir, _manifest=manifest, _artifacts=case_artifacts)
        if case_dir
        else None
    )
    evidence_inventory = (
        case_evidence_inventory(case_dir, artifacts=case_artifacts) if case_dir else []
    )
    # Reuse the inventory just built: the integrity report re-hashes every
    # artifact, and hashing the whole case twice per report is the dominant cost.
    integrity = (
        case_integrity_report(
            case_dir,
            artifacts=case_artifacts,
            _manifest=manifest,
            _inventory=evidence_inventory,
        )
        if case_dir
        else None
    )
    mastg = mastg_summary(artifacts)
    evidence_summary = summarize_evidence_inventory(evidence_inventory, artifacts)
    pdf_status = pdf_backend_status()

    highlights = build_highlights(
        case_summary=case_summary,
        integrity=integrity,
        evidence_summary=evidence_summary,
        mastg=mastg,
    )
    normalized_artifacts = _normalize_artifacts(artifacts)
    preview_source = evidence_inventory if evidence_inventory else normalized_artifacts
    row_count = len(normalized_artifacts)
    if row_count > 0 and all("top-level artifact row" not in item for item in highlights):
        highlights.append(
            f"Report payload includes {row_count} top-level artifact row(s) for review."
        )

    runtime_session_replays = (
        _runtime_session_replays(case_dir, manifest) if case_dir and manifest else []
    )
    (
        traffic_analyses,
        all_traffic_analyses,
        traffic_captures,
        traffic_summary,
        traffic_skipped,
    ) = _traffic_sections(evidence_inventory)
    all_apk_analyses, apk_skipped = _apk_analyses(evidence_inventory)
    apk_analyses = all_apk_analyses[:_APK_LIMIT]
    # One flat row per merged package, for the report's CSV export: the export
    # carries every package while the page renders five of them.
    apk_analysis_rows = [_apk_csv_row(item) for item in all_apk_analyses]
    apk_summary = {
        "package_count": len(all_apk_analyses),
        "package_shown": len(apk_analyses),
        "package_hidden_count": len(all_apk_analyses) - len(apk_analyses),
        "packages_truncated": len(all_apk_analyses) > len(apk_analyses),
        "skipped_count": len(apk_skipped),
    }

    # Acquisition completeness (scan findings F-4, F-6): a source that could not be
    # read has to appear here, or a partly-read case exports as a clean result.
    # The analyses are part of the walked payload because a capture whose parse
    # failed is recorded there, not in the artifact rows: registered network
    # analyses and APK scans carry the outcome of the read that produced them.
    acquisition = summarize_acquisition(
        {
            "artifacts": artifacts,
            "evidence": evidence_inventory,
            "traffic_analyses": all_traffic_analyses,
            "apk_analyses": all_apk_analyses,
        }
    )
    acquisition_details = [
        f"{failure['source']}: {failure['operation']} ({failure['error']})"
        for failure in acquisition["failures"][:10]
    ]
    # The section lists ten details out of a bounded slice, so say what it left
    # out rather than letting the reader take ten for the whole case.
    omitted = acquisition["failed_total"] - len(acquisition_details)
    if omitted > 0:
        acquisition_details.append(f"... and {omitted} more not listed")
    acquisition_section = {
        "title": "Acquisition completeness",
        "summary": acquisition["summary"] or "All examined sources were read.",
        "status": "high" if acquisition["status"] == "partial" else "low",
        "details": acquisition_details,
    }
    if acquisition["status"] == "partial":
        highlights.insert(
            0,
            f"Acquisition is incomplete: {acquisition['summary']} "
            f"(affects {', '.join(acquisition['sources'][:3])}).",
        )

    preview_notes = [
        "Report preview is derived from current case inventory and may lag manual file edits until artifacts are re-registered.",
        "Review integrity and chain-of-custody sections before exporting final evidentiary packages.",
    ]
    if acquisition["status"] == "partial":
        preview_notes.append(
            f"Partial acquisition: {acquisition['failed_total']} source(s) unreadable; "
            "treat the affected sections as incomplete."
        )

    return {
        "case_id": resolved_case_id,
        "case_title": manifest.title if manifest else None,
        "examiner": manifest.examiner if manifest else None,
        "generated_at": generated,
        "case_dir": str(case_dir) if case_dir else None,
        "runtime_session_replays": runtime_session_replays,
        "traffic_analyses": traffic_analyses,
        # The dataset behind the page: every parsed analysis, not the five the
        # report renders. The export payload (and the CSV built from it) reads
        # this, so a download describes the case rather than the page.
        "all_traffic_analyses": all_traffic_analyses,
        "traffic_captures": traffic_captures,
        "traffic_summary": traffic_summary,
        "traffic_skipped": traffic_skipped,
        "apk_analyses": apk_analyses,
        "apk_skipped": apk_skipped,
        "apk_analysis_rows": apk_analysis_rows,
        "apk_summary": apk_summary,
        "highlights": highlights,
        "artifacts": normalized_artifacts,
        "artifact_preview_rows": [row for row in preview_source[:25] if isinstance(row, dict)],
        "mastg": mastg,
        "case_summary": case_summary,
        "evidence_inventory": evidence_inventory,
        "evidence_summary": evidence_summary,
        "integrity": integrity,
        "custody_preview": {
            "artifact_count": len(evidence_inventory),
            "examiner": manifest.examiner if manifest else None,
            "case_manifest_backed": bool(manifest),
        },
        "acquisition": acquisition,
        "report_sections": [
            *build_report_sections(
                evidence_summary=evidence_summary,
                mastg=mastg,
                pdf_backend_status=pdf_status,
                integrity=integrity,
            ),
            acquisition_section,
        ],
        "report_preview": {
            "pdf_backend_status": pdf_status,
            "template_readiness": "complete" if evidence_inventory else "partial",
            "notes": preview_notes,
        },
        "report_metrics": {
            "artifact_row_count": row_count,
            "evidence_item_count": len(evidence_inventory),
            "mastg_reference_count": len(mastg.get("mastg_ids") or []),
            "integrity_verified_count": int(
                ((integrity or {}).get("summary") or {}).get("verified_count") or 0
            ),
            "total_findings": row_count,
            "total_artifact_count": len(evidence_inventory),
        },
        "operator_guidance": [
            "Treat generated reports as summaries over preserved case artifacts, not replacements for original evidence.",
            "Review integrity and chain-of-custody sections before sharing downstream or exporting bundles externally.",
            "Use the feature matrix and dependency doctor to verify maturity and environment readiness for optional workflows.",
        ],
    }


_FRIDA_EVENT_TAIL_LIMIT = 40
_FRIDA_SESSION_LIMIT = 10
_FRIDA_HOOK_LIMIT = 12
_FRIDA_HOOK_RE = re.compile(r"([A-Za-z_$][\w$]*(\.[A-Za-z_$][\w$]*)+)")


def _event_line_class(event: dict[str, Any]) -> str:
    """Map a runtime event level to a terminal-line CSS class."""
    level = str(event.get("level") or "info").lower()
    if level in {"error", "critical", "fail", "fatal"}:
        return "error"
    if level in {"warn", "warning"}:
        return "warn"
    if level in {"success", "ok"}:
        return "success"
    return "info"


def _session_status_class(status: str | None) -> str:
    """Map a runtime session status to the report's severity badge palette."""
    value = str(status or "").lower()
    if value in {"failed", "detached", "error"}:
        return "high"
    if value in {"reconnecting", "reconnect"}:
        return "medium"
    if value in {"active", "connected", "attached"}:
        return "low"
    return "info"


def _extract_hooked_functions(events: Sequence[dict[str, Any]]) -> tuple[list[str], int]:
    """Derive hooked functions from runtime message events.

    Recognizes the engine's script message formats: ``CALL Class.method``
    (auto-generated tracer output) and ``[script_tag] Class.method ...``
    (built-in hook/SSL-bypass scripts). Returns the capped list plus a count
    of how many additional distinct functions were seen.
    """
    functions: list[str] = []
    seen: set[str] = set()
    for event in events:
        if not isinstance(event, dict):
            continue
        if event.get("event_type") not in (None, "message"):
            continue
        message = str(event.get("message") or "").strip()
        if not message or message.startswith("Tracing "):
            continue
        candidate: str | None = None
        if message.startswith("CALL "):
            rest = message[5:].strip()
            candidate = rest.split()[0] if rest else None
        else:
            stripped = re.sub(r"^\[[^\]]+\]\s*", "", message)
            match = _FRIDA_HOOK_RE.search(stripped)
            if match:
                candidate = match.group(1)
        if candidate and candidate not in seen:
            seen.add(candidate)
            functions.append(candidate)
    more = max(len(functions) - _FRIDA_HOOK_LIMIT, 0)
    return functions[:_FRIDA_HOOK_LIMIT], more


def _session_duration_seconds(started_at_utc: str | None, ended_at_utc: str | None) -> int | None:
    def _parse(value: str | None) -> datetime | None:
        if not value:
            return None
        try:
            return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None

    start = _parse(started_at_utc)
    end = _parse(ended_at_utc)
    if start is None or end is None:
        return None
    return max(int((end - start).total_seconds()), 0)


def _format_duration(seconds: int | None) -> str | None:
    if seconds is None:
        return None
    if seconds < 60:
        return f"{seconds}s"
    return f"{seconds // 60}m {seconds % 60}s"


def _runtime_session_replays(
    case_dir: pathlib.Path, manifest: CaseManifest
) -> list[dict[str, Any]]:
    """Build per-session replay payloads for the Frida tab.

    Each replay carries the session summary (metadata + counters), the tail of
    recorded JSONL events (decorated with a terminal-line CSS class), a
    deduplicated hooked-functions list, the loaded script inventory, and
    telemetry counts (levels, types, duration).
    """
    sessions = sorted(
        manifest.runtime_sessions,
        key=lambda session: session.updated_at_utc,
        reverse=True,
    )[:_FRIDA_SESSION_LIMIT]
    replays: list[dict[str, Any]] = []
    for session in sessions:
        events = [
            {**event, "line_class": _event_line_class(event)}
            for event in _runtime_session_logs_tail(
                case_dir, session, limit=_FRIDA_EVENT_TAIL_LIMIT
            )
        ]
        hooked_functions, hooked_more = _extract_hooked_functions(events)
        level_counts: dict[str, int] = {}
        type_counts: dict[str, int] = {}
        for event in events:
            level = str(event.get("level") or "info")
            level_counts[level] = level_counts.get(level, 0) + 1
            event_type = str(event.get("event_type") or "event")
            type_counts[event_type] = type_counts.get(event_type, 0) + 1
        scripts = [
            {
                "script_id": script.script_id,
                "label": script.label,
                "sha256": script.sha256,
                "sha256_short": (script.sha256 or "")[:12],
                "preview": (script.metadata or {}).get("preview"),
            }
            for script in session.script_inventory
        ]
        duration = _session_duration_seconds(session.started_at_utc, session.ended_at_utc)
        replays.append(
            {
                "session": {
                    **_runtime_session_summary_payload(session),
                    "status_class": _session_status_class(session.status),
                },
                "events": events,
                "hooked_functions": hooked_functions,
                "hooked_function_more": hooked_more,
                "scripts": scripts,
                "telemetry": {
                    "levels": level_counts,
                    "types": type_counts,
                    "duration_seconds": duration,
                    "duration_display": _format_duration(duration),
                },
            }
        )
    return replays


_TRAFFIC_ANALYSIS_CATEGORIES = {"network-analysis", "network-api-discovery"}
_TRAFFIC_CAPTURE_CATEGORY = "network-capture"
_TRAFFIC_ANALYSIS_LIMIT = 5
_TRAFFIC_JSON_SIZE_LIMIT = 4 * 1024 * 1024


def _http_status_class(status_code: Any) -> str:
    """Map an HTTP status code to the report's severity badge palette."""
    code = str(status_code or "")
    if code.startswith("2"):
        return "low"
    if code.startswith("3"):
        return "info"
    if code.startswith("4"):
        return "medium"
    if code.startswith("5"):
        return "high"
    return "info"


def _protocol_rows(protocols: Any) -> list[dict[str, Any]]:
    """Normalize the protocols payload (dict or list) into row dicts."""
    if isinstance(protocols, dict):
        return [{"name": name, "count": count} for name, count in sorted(protocols.items())]
    if isinstance(protocols, list):
        return [item for item in protocols if isinstance(item, dict)]
    return []


def _dict_rows(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    return []


def _traffic_parse_failures(data: dict[str, Any]) -> list[dict[str, str]]:
    """Return acquisition failures recorded by a stored network analysis.

    The stored ``acquisition_errors`` list is authoritative when present — the
    module that parsed the capture wrote it, and rebuilding the entry here would
    let the two drift apart. Analyses stored before that field existed are read
    from ``status``/``error`` instead.
    """
    recorded = data.get("acquisition_errors")
    if isinstance(recorded, list) and recorded:
        return [
            {
                "source": str(item.get("source") or "network capture"),
                "operation": str(item.get("operation") or "parse network capture"),
                "error": str(item.get("error") or "recorded without a message"),
            }
            for item in recorded
            if isinstance(item, dict)
        ]
    error = data.get("error")
    if str(data.get("status") or "").lower() != "failed" or not isinstance(error, str) or not error:
        return []
    return [
        {
            "source": str(data.get("input_path") or data.get("pcap") or "network capture"),
            "operation": "parse network capture",
            "error": error,
        }
    ]


def _load_analysis_json(
    artifact_row: dict[str, Any],
    *,
    size_limit: int,
) -> tuple[dict[str, Any] | None, dict[str, str] | None]:
    """Read one registered analysis JSON, or say why it was not read.

    A report must not turn a skipped read into "nothing was registered"
    (rule 4), so every caller gets either the parsed object or a row naming
    the artifact and the reason. The template renders that row beside the
    section instead of the empty-state sentence.

    Args:
        artifact_row: One evidence-inventory row.
        size_limit: Largest file this report will parse.

    Returns:
        ``(data, None)`` when the file parsed, else ``(None, skip)`` where
        ``skip`` carries ``artifact_id``, ``path``, ``category`` and ``reason``.
    """
    raw_path = str(artifact_row.get("absolute_path") or artifact_row.get("path") or "")
    path = pathlib.Path(raw_path)
    skip = {
        "artifact_id": str(artifact_row.get("artifact_id") or ""),
        "path": str(artifact_row.get("path") or raw_path or "unknown"),
        "category": str(artifact_row.get("category") or ""),
        "reason": "",
    }
    if not raw_path or not path.is_file():
        skip["reason"] = "the file is missing"
        return None, skip
    try:
        if path.stat().st_size > size_limit:
            skip["reason"] = f"it is larger than the {size_limit // (1024 * 1024)} MiB report cap"
            return None, skip
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        skip["reason"] = f"it could not be read ({type(exc).__name__})"
        return None, skip
    if not isinstance(data, dict):
        skip["reason"] = "it does not contain a JSON object"
        return None, skip
    return data, None


def _traffic_analysis_payload(
    artifact_row: dict[str, Any],
) -> tuple[dict[str, Any] | None, dict[str, str] | None]:
    """Load and normalize one registered network-analysis JSON artifact.

    Returns the normalized payload, or ``None`` plus the reason the row was
    skipped, so the tab can name it rather than print "none registered".
    """
    data, skipped = _load_analysis_json(artifact_row, size_limit=_TRAFFIC_JSON_SIZE_LIMIT)
    if data is None:
        return None, skipped

    http = data.get("http") if isinstance(data.get("http"), dict) else {}
    requests = [item for item in http.get("requests") or [] if isinstance(item, dict)]
    responses = [item for item in http.get("responses") or [] if isinstance(item, dict)]
    tls = data.get("tls") if isinstance(data.get("tls"), dict) else {}
    dns = data.get("dns") if isinstance(data.get("dns"), dict) else {}
    connections = data.get("connections") if isinstance(data.get("connections"), dict) else {}
    summary = data.get("summary") if isinstance(data.get("summary"), dict) else {}
    category = str(artifact_row.get("category") or data.get("category") or "network-analysis")
    hosts = [str(item) for item in (http.get("hosts") or data.get("hosts") or []) if str(item)]
    return {
        "artifact_id": artifact_row.get("artifact_id"),
        "category": category,
        "category_label": (
            "API Discovery" if category == "network-api-discovery" else "Traffic Analysis"
        ),
        "path": artifact_row.get("path"),
        "source_command": artifact_row.get("source_command") or data.get("source_command"),
        "created_at_utc": artifact_row.get("created_at_utc"),
        "description": artifact_row.get("description"),
        "input_path": data.get("input_path") or data.get("pcap"),
        # A stored analysis of a capture that failed to parse must not read as a
        # capture with no traffic: carry the outcome and the reason with it.
        "status": data.get("status"),
        "error": data.get("error"),
        "acquisition_errors": _traffic_parse_failures(data),
        "metrics": {
            "total_packets": data.get("total_packets"),
            "request_count": int(http.get("request_count") or len(requests)),
            "response_count": int(http.get("response_count") or len(responses)),
            "host_count": int(summary.get("host_count") or len(hosts)),
            "dns_query_count": int(summary.get("dns_query_count") or dns.get("query_count") or 0),
            "tls_server_name_count": int(
                summary.get("tls_server_name_count")
                or tls.get("server_name_count")
                or len(tls.get("server_names") or [])
            ),
            "connection_edge_count": int(
                summary.get("connection_edge_count") or connections.get("edge_count") or 0
            ),
            "endpoint_count": int(
                summary.get("endpoint_count") or len(data.get("endpoints") or [])
            ),
            "protocol_count": int(
                summary.get("protocol_count") or len(_protocol_rows(data.get("protocols")))
            ),
            "parameter_key_count": int(
                summary.get("parameter_key_count") or len(data.get("parameter_keys") or [])
            ),
        },
        "protocols": _protocol_rows(data.get("protocols")),
        "top_ports": _dict_rows(data.get("top_ports")),
        "http": {
            "request_count": int(http.get("request_count") or len(requests)),
            "response_count": int(http.get("response_count") or len(responses)),
            "host_count": int(http.get("host_count") or len(hosts)),
            "top_methods": _dict_rows(http.get("top_methods")),
            "top_status_codes": _dict_rows(http.get("top_status_codes")),
            "hosts": hosts[:25],
            "requests": requests[:25],
            "responses": [
                {**item, "status_class": _http_status_class(item.get("status_code"))}
                for item in responses[:25]
            ],
        },
        "tls": {
            "server_name_count": int(
                tls.get("server_name_count") or len(tls.get("server_names") or [])
            ),
            "server_names": [str(item) for item in tls.get("server_names") or [] if str(item)][:25],
            "top_server_names": _dict_rows(tls.get("top_server_names")),
            "alpn": _dict_rows(tls.get("alpn")),
        },
        "dns": {
            "query_count": int(dns.get("query_count") or 0),
            "top_domains": _dict_rows(dns.get("top_domains")),
            "top_answers": _dict_rows(dns.get("top_answers")),
            "domains": [str(item) for item in dns.get("domains") or [] if str(item)][:25],
        },
        "connections": {
            "node_count": int(connections.get("node_count") or 0),
            "edge_count": int(connections.get("edge_count") or 0),
            "top_destinations": _dict_rows(connections.get("top_destinations")),
            "edges": _dict_rows(connections.get("edges"))[:25],
        },
        "endpoints": _dict_rows(data.get("endpoints"))[:25],
        "endpoint_groups": _dict_rows(data.get("endpoint_groups"))[:10],
        "review_notes": [str(item) for item in data.get("review_notes") or [] if str(item)],
    }, None


def _traffic_sections(
    evidence_inventory: Sequence[dict[str, Any]],
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    dict[str, Any],
    list[dict[str, str]],
]:
    """Split the inventory into a traffic page, population, captures, a rollup, skips.

    Analyses are parsed from registered ``network-analysis`` /
    ``network-api-discovery`` JSON artifacts (the parsed, report-ready form of
    a capture). Raw ``network-capture`` artifacts are listed separately so
    examiners can see captures that were never analysed.

    The first value is the page the report renders, capped at
    ``_TRAFFIC_ANALYSIS_LIMIT``; the second is every parsed analysis. The rollup
    sums the population, not the page — a count computed after the slice read as
    case-wide while describing five analyses, and a failed capture beyond the cap
    never reached the acquisition section (scan F-16). The fifth value names
    every analysis artifact that was registered but not parsed, with its
    reason, so the report can say that instead of "none registered".
    """
    analyses: list[dict[str, Any]] = []
    captures: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    for row in evidence_inventory:
        category = str(row.get("category") or "")
        if category in _TRAFFIC_ANALYSIS_CATEGORIES:
            payload, skip = _traffic_analysis_payload(row)
            if payload is not None:
                analyses.append(payload)
            elif skip is not None:
                skipped.append(skip)
        elif category == _TRAFFIC_CAPTURE_CATEGORY:
            captures.append(
                {
                    "artifact_id": row.get("artifact_id"),
                    "path": row.get("path"),
                    "device_serial": row.get("device_serial"),
                    "source_command": row.get("source_command"),
                    "created_at_utc": row.get("created_at_utc"),
                    "status": row.get("status"),
                }
            )
    analyses.sort(key=lambda item: str(item.get("created_at_utc") or ""), reverse=True)
    shown = analyses[:_TRAFFIC_ANALYSIS_LIMIT]
    summary = {
        # Every analysis the case holds, beside how many of them the page shows.
        "analysis_count": len(analyses),
        "analysis_shown": len(shown),
        "analysis_hidden_count": len(analyses) - len(shown),
        "analyses_truncated": len(analyses) > len(shown),
        "capture_count": len(captures),
        "skipped_count": len(skipped),
        "request_count": sum(int(item["metrics"]["request_count"] or 0) for item in analyses),
        "response_count": sum(int(item["metrics"]["response_count"] or 0) for item in analyses),
        "host_count": sum(int(item["metrics"]["host_count"] or 0) for item in analyses),
        "tls_server_name_count": sum(
            int(item["metrics"]["tls_server_name_count"] or 0) for item in analyses
        ),
        "total_packets": sum(
            int(item["metrics"]["total_packets"] or 0)
            for item in analyses
            if item["metrics"]["total_packets"] is not None
        ),
    }
    return shown, analyses, captures, summary, skipped


_APK_ANALYSIS_CATEGORIES = {
    "apk-analysis",
    "apk-vulnerability",
    "apk-permissions",
    "apk-scan",
    "apk-decompile-report",
    "apk-decompile-manifest",
}
_APK_LIMIT = 5
_APK_JSON_SIZE_LIMIT = 4 * 1024 * 1024

_APK_FLAG_SPECS = (
    ("debuggable", "Debuggable", True),
    ("allow_backup", "AllowBackup", True),
    ("uses_cleartext_traffic", "Cleartext traffic", True),
    ("network_security_config", "Network security config", False),
)

_APK_STRING_STAT_LABELS = (
    ("scanned_file_count", "Scanned files"),
    ("url_count", "URLs"),
    ("host_count", "Hosts"),
    ("secret_indicator_count", "Secret indicators"),
    ("certificate_pin_indicator_count", "Cert pins"),
    ("library_count", "Libraries"),
    ("tracker_count", "Trackers"),
    ("code_signal_count", "Code signals"),
    ("native_library_count", "Native libs"),
    ("jni_entry_point_count", "JNI entry points"),
)


def _load_json_artifact(
    artifact_row: dict[str, Any],
) -> tuple[dict[str, Any] | None, dict[str, str] | None]:
    """Load one registered APK analysis, or say why it was not loaded."""
    return _load_analysis_json(artifact_row, size_limit=_APK_JSON_SIZE_LIMIT)


def _first_non_empty(*values: Any) -> Any:
    for value in values:
        if value:
            return value
    return None


def _manifest_from_payload(payload: dict[str, Any], category: str) -> dict[str, Any]:
    manifest = payload.get("manifest")
    if isinstance(manifest, dict):
        return manifest
    if category == "apk-decompile-manifest":
        return payload
    return {}


def _merge_apk_findings(existing: list[dict[str, Any]], incoming: Any) -> list[dict[str, Any]]:
    seen = {str(item.get("id") or "") for item in existing}
    for item in incoming or []:
        if not isinstance(item, dict):
            continue
        key = str(item.get("id") or "")
        if key and key in seen:
            continue
        if key:
            seen.add(key)
        existing.append(item)
    return existing


def _apk_flag_rows(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for key, label, risky_when_true in _APK_FLAG_SPECS:
        value = manifest.get(key)
        if value is None:
            continue
        if isinstance(value, bool):
            rows.append({"label": label, "enabled": value, "risk": value and risky_when_true})
        elif isinstance(value, str) and value.lower() in {"true", "false"}:
            enabled = value.lower() == "true"
            rows.append({"label": label, "enabled": enabled, "risk": enabled and risky_when_true})
        else:
            rows.append({"label": label, "enabled": True, "risk": False, "detail": str(value)})
    return rows


def _apk_analyses(
    evidence_inventory: Sequence[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Merge registered APK analysis artifacts into per-package cards.

    Each package is a merge of whatever is available across ``apk analyze``,
    ``apk vulnerability``, ``apk permissions``, ``apk scan``, and decompile
    artifacts: manifest, permissions (with risk), signing/certificates,
    decompiled-string previews, findings, CVEs, and YARA matches. The second
    value names every artifact that was registered but could not be read, so
    the tab can name it instead of printing "none registered".
    """
    by_package: dict[str, dict[str, Any]] = {}
    skipped: list[dict[str, str]] = []
    for row in evidence_inventory:
        category = str(row.get("category") or "")
        if category not in _APK_ANALYSIS_CATEGORIES:
            continue
        payload, skip = _load_json_artifact(row)
        if payload is None:
            if skip is not None:
                skipped.append(skip)
            continue
        package = str(payload.get("package") or "unknown")
        entry = by_package.setdefault(
            package,
            {
                "package": package,
                "manifest": {},
                "permission_risk": None,
                "signing": {},
                "string_analysis": {},
                "findings": [],
                "risk_summary": None,
                "cve_summary": None,
                "dex_headers": [],
                "scan_matches": [],
                "scan_engine": None,
                "artifacts": [],
            },
        )
        manifest = _manifest_from_payload(payload, category)
        entry["manifest"] = {
            **manifest,
            **{key: value for key, value in entry["manifest"].items() if value is not None},
        }
        entry["permission_risk"] = _first_non_empty(
            entry["permission_risk"], payload.get("permission_risk")
        )
        entry["signing"] = _first_non_empty(
            entry["signing"], payload.get("signing"), manifest.get("signing")
        )
        entry["string_analysis"] = _first_non_empty(
            entry["string_analysis"],
            payload.get("string_analysis"),
            manifest.get("string_analysis"),
        )
        entry["risk_summary"] = _first_non_empty(entry["risk_summary"], payload.get("risk_summary"))
        entry["cve_summary"] = _first_non_empty(entry["cve_summary"], payload.get("cve_summary"))
        if payload.get("dex_headers"):
            entry["dex_headers"] = [
                item for item in payload["dex_headers"] if isinstance(item, dict)
            ]
        if payload.get("matches") is not None:
            entry["scan_matches"] = [item for item in payload["matches"] if isinstance(item, dict)]
            entry["scan_engine"] = _first_non_empty(payload.get("engine"), entry["scan_engine"])
        if payload.get("findings"):
            entry["findings"] = _merge_apk_findings(entry["findings"], payload["findings"])
        entry["artifacts"].append(
            {
                "artifact_id": row.get("artifact_id"),
                "category": category,
                "source_command": row.get("source_command"),
            }
        )

    analyses: list[dict[str, Any]] = []
    for entry in by_package.values():
        manifest = entry["manifest"]
        sdk = manifest.get("sdk") if isinstance(manifest.get("sdk"), dict) else {}
        component_summary = (
            manifest.get("component_summary")
            if isinstance(manifest.get("component_summary"), dict)
            else {}
        )
        permission_risk = entry["permission_risk"]
        if not isinstance(permission_risk, dict):
            permission_risk = {}
        risk_summary = entry["risk_summary"]
        if not isinstance(risk_summary, dict):
            risk_summary = None
        signing = entry["signing"] if isinstance(entry["signing"], dict) else {}
        strict_value = signing.get("strict_verification")
        strict = strict_value if isinstance(strict_value, dict) else {}
        strings = entry["string_analysis"] if isinstance(entry["string_analysis"], dict) else {}
        string_stats = [
            {"name": label, "count": int((strings.get("stats") or {}).get(key) or 0)}
            for key, label in _APK_STRING_STAT_LABELS
            if int((strings.get("stats") or {}).get(key) or 0) > 0
        ]
        analyses.append(
            {
                "package": entry["package"],
                "app_name": manifest.get("app_name"),
                "main_activity": manifest.get("main_activity"),
                "version_name": manifest.get("version_name"),
                "version_code": manifest.get("version_code"),
                "sdk": {
                    "min": sdk.get("min"),
                    "target": sdk.get("target"),
                    "max": sdk.get("max"),
                },
                "flags": _apk_flag_rows(manifest),
                "component_counts": [
                    {"name": "Activities", "count": len(manifest.get("activities") or [])},
                    {"name": "Services", "count": len(manifest.get("services") or [])},
                    {"name": "Receivers", "count": len(manifest.get("receivers") or [])},
                    {"name": "Providers", "count": len(manifest.get("providers") or [])},
                ],
                "exported_total": int(component_summary.get("exported_total") or 0),
                "browsable_deeplink_total": int(
                    component_summary.get("browsable_deeplink_total") or 0
                ),
                "permissions": [str(item) for item in manifest.get("permissions") or []],
                "permission_risk": {
                    "score": int(permission_risk.get("score") or 0),
                    "risks": [
                        item
                        for item in (permission_risk.get("risks") or [])
                        if isinstance(item, dict)
                    ],
                },
                "uses_libraries": [str(item) for item in manifest.get("uses_libraries") or []],
                "features": [str(item) for item in manifest.get("features") or []],
                "deeplinks": [str(item) for item in manifest.get("deeplinks") or []],
                "signing_view": {
                    "schemes": {
                        str(key): bool(value)
                        for key, value in (signing.get("schemes") or {}).items()
                    },
                    "certificates": [
                        {
                            "subject": item.get("subject"),
                            "issuer": item.get("issuer"),
                            "serial_number": item.get("serial_number"),
                            "signature_algorithm": item.get("signature_algorithm"),
                            "sha256_short": (item.get("sha256") or "")[:12],
                            "is_debug_or_test": item.get("is_debug_or_test"),
                        }
                        for item in (signing.get("certificates") or [])
                        if isinstance(item, dict)
                    ],
                    "signature_algorithms": [
                        str(item) for item in (signing.get("signature_algorithms") or [])
                    ],
                    "has_debug_or_test_certificate": bool(
                        signing.get("has_debug_or_test_certificate")
                    ),
                    "meta_inf_signers": [
                        str(item) for item in (signing.get("meta_inf_signers") or [])
                    ],
                    "strict_verification": {
                        "status": strict.get("status"),
                        "findings": [
                            item
                            for item in (strict.get("findings") or [])
                            if isinstance(item, dict)
                        ],
                        "recommended_next": strict.get("recommended_next"),
                    },
                },
                "string_stats": string_stats,
                "code_signals": [
                    item for item in (strings.get("code_signals") or []) if isinstance(item, dict)
                ],
                "string_urls": [
                    item for item in (strings.get("urls") or []) if isinstance(item, dict)
                ],
                "string_hosts": [
                    item for item in (strings.get("hosts") or []) if isinstance(item, dict)
                ],
                "secret_indicators": [
                    item
                    for item in (strings.get("hardcoded_secret_indicators") or [])
                    if isinstance(item, dict)
                ],
                "cert_pins": [
                    item
                    for item in (strings.get("certificate_pin_indicators") or [])
                    if isinstance(item, dict)
                ],
                "native_libraries": [
                    item
                    for item in (strings.get("native_libraries") or [])
                    if isinstance(item, dict)
                ],
                "findings": entry["findings"],
                "risk_level": (risk_summary or {}).get("level"),
                "risk_score": (risk_summary or {}).get("score"),
                "cve_summary": entry["cve_summary"],
                "dex_headers": entry["dex_headers"],
                "scan_matches": entry["scan_matches"],
                "scan_engine": entry["scan_engine"],
                "artifacts": entry["artifacts"],
            }
        )

    def _risk_rank(item: dict[str, Any]) -> int:
        if item.get("risk_score") is not None:
            return int(item["risk_score"])
        return int(item["permission_risk"]["score"])

    analyses.sort(key=lambda item: (-_risk_rank(item), str(item["package"])))
    # The caller slices for display; the acquisition section needs every package,
    # or a scan that failed outside the page is never reported (scan F-16).
    return analyses, skipped


def _apk_csv_row(analysis: dict[str, Any]) -> dict[str, Any]:
    """Flatten one merged package card into a CSV row.

    The card carries the manifest, every finding and the whole string-analysis
    preview, which is why the page caps it at five. A CSV needs the columns an
    examiner filters on, so the export row is built here: every package is
    exported without embedding a payload the page never renders.
    """
    flags = {
        str(row.get("label")): row.get("enabled")
        for row in analysis.get("flags") or []
        if isinstance(row, dict)
    }
    sdk_value = analysis.get("sdk")
    sdk = sdk_value if isinstance(sdk_value, dict) else {}
    permission_value = analysis.get("permission_risk")
    permission_risk = permission_value if isinstance(permission_value, dict) else {}
    signing_value = analysis.get("signing_view")
    signing = signing_value if isinstance(signing_value, dict) else {}
    strict_value = signing.get("strict_verification")
    strict = strict_value if isinstance(strict_value, dict) else {}
    artifacts = [item for item in analysis.get("artifacts") or [] if isinstance(item, dict)]
    return {
        "package": analysis.get("package"),
        "app_name": analysis.get("app_name"),
        "version_name": analysis.get("version_name"),
        "version_code": analysis.get("version_code"),
        "min_sdk": sdk.get("min"),
        "target_sdk": sdk.get("target"),
        "risk_level": analysis.get("risk_level"),
        "risk_score": analysis.get("risk_score"),
        "permission_score": permission_risk.get("score"),
        "permissions": list(analysis.get("permissions") or []),
        "exported_components": analysis.get("exported_total"),
        "browsable_deeplinks": analysis.get("browsable_deeplink_total"),
        "debuggable": flags.get("Debuggable"),
        "allow_backup": flags.get("AllowBackup"),
        "cleartext_traffic": flags.get("Cleartext traffic"),
        "findings": len(analysis.get("findings") or []),
        "scan_matches": len(analysis.get("scan_matches") or []),
        "strict_verification": strict.get("status"),
        "artifacts": "; ".join(
            f"{item.get('artifact_id')} ({item.get('category')})" for item in artifacts
        ),
    }


_COMPARISON_METRIC_KEYS = (
    ("artifact_row_count", "Artifact rows (payload)"),
    ("evidence_item_count", "Evidence inventory items"),
    ("mastg_reference_count", "MASTG references"),
    ("integrity_verified_count", "Integrity verified"),
    ("total_findings", "Total findings"),
    ("total_artifact_count", "Registered artifacts"),
)

_COMPARISON_ARTIFACT_FIELDS = (
    "category",
    "source_command",
    "device_serial",
    "status",
    "recorded_sha256",
    "recorded_size_bytes",
    "description",
)

_SEVERITY_ORDER = ("critical", "high", "medium", "low", "info")


def _comparison_side_header(context: dict[str, Any], *, label: str | None) -> dict[str, Any]:
    """Compact case identity block for one side of a comparison."""
    summary = context.get("case_summary") or {}
    integrity = context.get("integrity") or {}
    summary_block = integrity.get("summary") or {}
    return {
        "label": label or str(context.get("case_id") or "Case"),
        "case_id": context.get("case_id"),
        "title": context.get("case_title"),
        "examiner": context.get("examiner"),
        "generated_at": context.get("generated_at"),
        "created_at_utc": summary.get("created_at_utc"),
        "artifact_count": len(context.get("evidence_inventory") or []),
        "verified_count": int(summary_block.get("verified_count") or 0),
        "modified_count": int(summary_block.get("modified_count") or 0),
        "missing_count": int(summary_block.get("missing_count") or 0),
    }


def _comparison_metric_rows(left: dict[str, Any], right: dict[str, Any]) -> list[dict[str, Any]]:
    """Side-by-side rows over curated numeric metrics with a delta + status."""
    left_metrics = left.get("report_metrics") or {}
    right_metrics = right.get("report_metrics") or {}
    rows: list[dict[str, Any]] = []
    for key, label in _COMPARISON_METRIC_KEYS:
        lv = left_metrics.get(key)
        rv = right_metrics.get(key)
        if lv is None and rv is None:
            continue
        if lv == rv:
            status = "same"
            delta = 0
        else:
            status = "changed"
            try:
                delta = int(rv or 0) - int(lv or 0)
            except (TypeError, ValueError):
                delta = None
        rows.append(
            {
                "key": key,
                "label": label,
                "left": lv,
                "right": rv,
                "delta": delta,
                "status": status,
            }
        )
    return rows


def _comparison_artifact_diff(
    left: dict[str, Any], right: dict[str, Any]
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Union-diff evidence inventory rows keyed by the artifact's stored path.

    Artifact ids are per-case counters (``artifact-0001`` exists in every case),
    so matching on them paired two unrelated files and called the pair "changed".
    The stored path is what identifies the same evidence across two cases.

    Rows present on both sides are "same" when every compared field matches
    and "changed" otherwise (with the differing fields listed). Rows on only
    one side are "left-only" / "right-only".
    """

    def _row_key(row: dict[str, Any]) -> str:
        return str(row.get("path") or row.get("artifact_id") or "")

    left_rows = {_row_key(row): row for row in left.get("evidence_inventory") or []}
    right_rows = {_row_key(row): row for row in right.get("evidence_inventory") or []}
    keys = [key for key in dict.fromkeys([*left_rows, *right_rows]) if key]

    summary = {"common": 0, "changed": 0, "left_only": 0, "right_only": 0}
    diff: list[dict[str, Any]] = []
    for key in keys:
        lrow = left_rows.get(key)
        rrow = right_rows.get(key)
        if lrow is not None and rrow is None:
            status = "left-only"
        elif rrow is not None and lrow is None:
            status = "right-only"
        else:
            changes = [
                field
                for field in _COMPARISON_ARTIFACT_FIELDS
                if lrow is not None
                and rrow is not None
                and (lrow.get(field) or None) != (rrow.get(field) or None)
            ]
            status = "changed" if changes else "same"
        if status == "same":
            summary["common"] = summary.get("common", 0) + 1
        else:
            summary_key = status.replace("-", "_")
            summary[summary_key] = summary.get(summary_key, 0) + 1
        diff.append(
            {
                "key": key,
                "status": status,
                "changes": changes if status == "changed" else [],
                "left": {
                    "path": (lrow or {}).get("path"),
                    "category": (lrow or {}).get("category"),
                    "source_command": (lrow or {}).get("source_command"),
                    "status": (lrow or {}).get("status"),
                    "recorded_size_bytes": (lrow or {}).get("recorded_size_bytes"),
                },
                "right": {
                    "path": (rrow or {}).get("path"),
                    "category": (rrow or {}).get("category"),
                    "source_command": (rrow or {}).get("source_command"),
                    "status": (rrow or {}).get("status"),
                    "recorded_size_bytes": (rrow or {}).get("recorded_size_bytes"),
                },
            }
        )
    return diff, summary


def _comparison_severity_counts(rows: Any) -> dict[str, int]:
    counts = dict.fromkeys(_SEVERITY_ORDER, 0)
    if isinstance(rows, list):
        for row in rows:
            if not isinstance(row, dict):
                continue
            severity = str(row.get("severity") or row.get("status") or "info").lower()
            if severity not in counts:
                severity = "info"
            counts[severity] += 1
    return counts


def _comparison_integrity_rows(left: dict[str, Any], right: dict[str, Any]) -> list[dict[str, Any]]:
    def _block(context: dict[str, Any]) -> dict[str, Any]:
        return (context.get("integrity") or {}).get("summary") or {}

    labels = (
        ("artifact_count", "Artifacts"),
        ("verified_count", "Verified"),
        ("modified_count", "Modified"),
        ("missing_count", "Missing"),
        ("unreadable_count", "Unreadable"),
        ("unsupported_count", "Unsupported"),
        ("custody_chain_status", "Custody chain"),
        ("case_record_status", "Case record"),
    )
    rows: list[dict[str, Any]] = []
    for key, label in labels:
        lv = _block(left).get(key)
        rv = _block(right).get(key)
        if lv is None and rv is None:
            continue
        status = "same" if lv == rv else "changed"
        rows.append({"key": key, "label": label, "left": lv, "right": rv, "status": status})
    return rows


def _comparison_category_rows(left: dict[str, Any], right: dict[str, Any]) -> list[dict[str, Any]]:
    def _counts(context: dict[str, Any]) -> dict[str, int]:
        return {
            str(item.get("name")): int(item.get("count") or 0)
            for item in (context.get("case_summary") or {}).get("artifacts_by_category") or []
            if isinstance(item, dict)
        }

    lc, rc = _counts(left), _counts(right)
    names = sorted({*lc, *rc})
    rows = []
    for name in names:
        lv, rv = lc.get(name), rc.get(name)
        status = "same" if lv == rv else "changed"
        rows.append({"key": name, "label": name, "left": lv, "right": rv, "status": status})
    return rows


def build_comparison_context(
    *,
    left_case_dir: pathlib.Path,
    right_case_dir: pathlib.Path,
    left_label: str | None = None,
    right_label: str | None = None,
) -> dict[str, Any]:
    """Build a comparison-report context over two case workspaces.

    The returned context carries the full (left) case report so the normal
    tabs render as usual, plus a ``comparison`` payload with side-by-side
    headers, metric rows, an artifact-level diff (added/removed/changed/
    identical), integrity and category rows, and summary counts.
    """
    left = build_report_context(
        case_id=None, artifacts=[], case_dir=left_case_dir, generated_at=None
    )
    right = build_report_context(
        case_id=None, artifacts=[], case_dir=right_case_dir, generated_at=None
    )
    left_id = str(left.get("case_id") or "CASE-A")
    right_id = str(right.get("case_id") or "CASE-B")
    artifact_diff, diff_summary = _comparison_artifact_diff(left, right)
    left_counts = _comparison_severity_counts(left.get("artifacts"))
    right_counts = _comparison_severity_counts(right.get("artifacts"))
    severity_rows = [
        {
            "key": severity,
            "label": severity.title(),
            "left": left_counts[severity],
            "right": right_counts[severity],
            "status": "same" if left_counts[severity] == right_counts[severity] else "changed",
        }
        for severity in _SEVERITY_ORDER
        if left_counts[severity] or right_counts[severity]
    ]
    comparison = {
        "enabled": True,
        "left": _comparison_side_header(left, label=left_label),
        "right": _comparison_side_header(right, label=right_label),
        "metrics": _comparison_metric_rows(left, right),
        "artifact_diff": artifact_diff,
        "summary": {
            "left_total": len(left.get("evidence_inventory") or []),
            "right_total": len(right.get("evidence_inventory") or []),
            **diff_summary,
        },
        "severity": severity_rows,
        "integrity": _comparison_integrity_rows(left, right),
        "categories": _comparison_category_rows(left, right),
        "heading": f"Comparing {left_id} vs {right_id}",
    }
    return {
        **left,
        "case_title": f"{left_id} vs {right_id}",
        "comparison": comparison,
    }
