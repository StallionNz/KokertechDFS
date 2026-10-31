from __future__ import annotations

import json
import pathlib
from typing import Any, cast

import click
from rich.console import Console

from dfs.core.case import (
    artifact_is_inside_case,
    case_certification_report,
    case_chain_of_custody_items,
    case_chain_of_custody_report,
    case_integrity_report,
    case_output_path,
    certification_exit_status,
    find_case_artifact,
    load_case_manifest,
    register_case_artifact,
    summarize_case_manifest,
)
from dfs.core.exceptions import ReportingError
from dfs.modules.reporting.certification import (
    canonical_json,
    parse_utc_instant,
    render_certification_text,
)
from dfs.modules.reporting.chain_of_custody import (
    EvidenceItem,
    generate_chain_of_custody,
    sign_report_file,
)
from dfs.modules.reporting.context import build_comparison_context, build_report_context
from dfs.modules.reporting.csv_export import export_csv
from dfs.modules.reporting.html_report import write_html_report
from dfs.modules.reporting.json_export import export_json
from dfs.modules.reporting.pdf_report import write_pdf_report

console = Console()


def _object_dict(value: object) -> dict[str, object]:
    return cast(dict[str, object], value) if isinstance(value, dict) else {}


def _case_path(case_dir: str | None) -> pathlib.Path | None:
    return pathlib.Path(case_dir) if case_dir else None


def _resolve_manifest(case_path: pathlib.Path | None) -> Any | None:
    return load_case_manifest(case_path) if case_path else None


def _resolve_case_id(case_id: str | None, case_path: pathlib.Path | None) -> str:
    manifest = _resolve_manifest(case_path)
    if case_id:
        return case_id
    if manifest:
        return str(manifest.case_id)
    raise click.BadParameter(
        "--case-id is required unless --case-dir points to a dfs case workspace"
    )


def _resolve_examiner(examiner: str | None, case_path: pathlib.Path | None) -> str:
    manifest = _resolve_manifest(case_path)
    if examiner:
        return examiner
    if manifest:
        return str(manifest.examiner)
    raise click.BadParameter(
        "--examiner is required unless --case-dir points to a dfs case workspace"
    )


def _default_output(case_path: pathlib.Path | None, *, filename: str) -> pathlib.Path:
    if not case_path:
        raise click.BadParameter(
            "--output is required unless --case-dir points to a dfs case workspace"
        )
    return case_output_path(case_path, area="reports", filename=filename)


def _artifact_payload(path: str | None, case_path: pathlib.Path | None) -> Any:
    if path:
        return json.loads(pathlib.Path(path).read_text())
    if case_path:
        return summarize_case_manifest(case_path)
    raise click.BadParameter(
        "--artifacts is required unless --case-dir points to a dfs case workspace"
    )


def _template_path(template: str) -> pathlib.Path:
    template_l = template.lower()
    if template_l == "executive":
        name = "executive_report.html"
    elif template_l == "chain_of_custody":
        name = "chain_of_custody.html"
    else:
        name = "technical_report.html"
    return pathlib.Path(__file__).resolve().parents[1] / "dfs" / "templates" / name


def _csv_rows(artifacts: Any, context: dict[str, object]) -> list[dict[str, object]]:
    if isinstance(artifacts, list) and all(isinstance(row, dict) for row in artifacts):
        return [cast(dict[str, object], row) for row in artifacts]
    evidence_inventory = context.get("evidence_inventory")
    if isinstance(evidence_inventory, list) and evidence_inventory:
        return [cast(dict[str, object], row) for row in evidence_inventory if isinstance(row, dict)]
    if isinstance(artifacts, dict):
        return [cast(dict[str, object], artifacts)]
    return [{"value": artifacts}]


def _register_output(
    case_path: pathlib.Path | None,
    *,
    output_path: pathlib.Path,
    category: str,
    source_command: str,
    case_id: str,
    input_paths: list[str] | None = None,
    metadata: dict[str, object] | None = None,
    description: str | None = None,
) -> None:
    if not case_path:
        return
    if not artifact_is_inside_case(case_path, output_path):
        # The report went where the caller asked for it. A case bundle cannot
        # carry that copy, so it is not registered rather than recorded as an
        # absolute path that verifies only on this machine (scan F-10).
        click.echo(
            f"note: {output_path} is outside case {case_path}; "
            "the report was written but not registered as an artifact.",
            err=True,
        )
        return
    register_case_artifact(
        case_dir=case_path,
        path=output_path,
        category=category,
        source_command=source_command,
        input_paths=input_paths or [],
        metadata={"case_id": case_id, **(metadata or {})},
        description=description,
    )


def _manual_evidence(
    case_path: pathlib.Path | None, evidence: tuple[str, ...]
) -> list[EvidenceItem]:
    if not case_path:
        return [EvidenceItem(name=pathlib.Path(path).name, path=path) for path in evidence]

    items: list[EvidenceItem] = []
    for path in evidence:
        artifact = find_case_artifact(case_path, path=path)
        if artifact:
            items.extend(case_chain_of_custody_items(case_path, artifacts=[artifact]))
        else:
            items.append(EvidenceItem(name=pathlib.Path(path).name, path=path))
    return items


def _render_integrity_text(report: dict[str, object]) -> str:
    summary = report["summary"]
    if not isinstance(summary, dict):
        raise click.ClickException("Integrity report summary is malformed")
    summary_dict = _object_dict(summary)
    custody_chain = _object_dict(report.get("custody_chain"))
    verification = _object_dict(custody_chain.get("verification"))
    lines = [
        f"Case integrity report: {report['case_id']}",
        f"Examiner: {report['examiner']}",
        f"Verified at: {report['verified_at_utc']}",
        "",
        "Summary:",
        f"- Artifacts: {summary_dict.get('artifact_count', 0)}",
        f"- Verified: {summary_dict.get('verified_count', 0)}",
        f"- Modified: {summary_dict.get('modified_count', 0)}",
        f"- Missing: {summary_dict.get('missing_count', 0)}",
        f"- Unreadable: {summary_dict.get('unreadable_count', 0)}",
        f"- Unsupported: {summary_dict.get('unsupported_count', 0)}",
        f"- External (outside the case): {summary_dict.get('external_count', 0)}",
        f"- Custody chain: {summary_dict.get('custody_chain_status', 'unknown')}",
        f"- Audit trail: {summary_dict.get('event_chain_status', 'unknown')}",
        f"- Case record: {summary_dict.get('case_record_status', 'unknown')}",
        "",
        "Custody chain:",
        f"- Entries: {custody_chain.get('entry_count', 0)}",
        f"- Chain head: {custody_chain.get('chain_head_sha256') or 'n/a'}",
        f"- Verification: {verification.get('status', 'unknown')}",
        "",
        f"Advisory: {report['advisory']}",
    ]
    return "\n".join(lines) + "\n"


@click.group(help="Generate reports (HTML/PDF/CSV/JSON)")
def report() -> None:
    pass


@report.command("generate")
@click.option("--case-id", required=False)
@click.option("--artifacts", type=click.Path(exists=True, dir_okay=False), required=False)
@click.option("--template", type=click.Choice(["technical", "executive"]), default="technical")
@click.option(
    "--format", "out_format", type=click.Choice(["html", "pdf", "json", "csv"]), default="html"
)
@click.option("--output", type=click.Path(dir_okay=False), required=False)
@click.option(
    "--case-dir", type=click.Path(exists=True, file_okay=False, dir_okay=True), required=False
)
def generate(
    case_id: str | None,
    artifacts: str | None,
    template: str,
    out_format: str,
    output: str | None,
    case_dir: str | None,
) -> None:
    case_path = _case_path(case_dir)
    resolved_case_id = _resolve_case_id(case_id, case_path)
    artifact_data = _artifact_payload(artifacts, case_path)
    context = build_report_context(
        case_id=resolved_case_id, artifacts=artifact_data, case_dir=case_path
    )
    output_path = (
        pathlib.Path(output)
        if output
        else _default_output(case_path, filename=f"{template}_{resolved_case_id}.{out_format}")
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    final_output_path = output_path
    final_format = out_format
    degraded = False

    if out_format == "html":
        write_html_report(_template_path(template), context, output_path)
    elif out_format == "pdf":
        pdf_result = write_pdf_report(
            _template_path(template),
            context,
            output_path,
            fallback_html_path=output_path.with_suffix(".html"),
        )
        final_output_path = pathlib.Path(str(pdf_result["output"]))
        final_format = str(pdf_result["format"])
        degraded = bool(pdf_result.get("degraded"))
    elif out_format == "json":
        export_json(context, output_path)
    else:
        export_csv(_csv_rows(artifact_data, context), output_path)

    if out_format == "pdf" and degraded:
        reason = pdf_result.get("reason") or "no PDF backend available"
        click.echo(
            f"WARNING: PDF output requested but unavailable ({reason}). "
            "Fell back to HTML; install weasyprint or xhtml2pdf for PDF rendering.",
            err=True,
        )

    _register_output(
        case_path,
        output_path=final_output_path,
        category=f"report-{final_format}",
        source_command="report generate",
        case_id=resolved_case_id,
        input_paths=[artifacts] if artifacts else [],
        metadata={
            "template": template,
            "format": final_format,
            "requested_format": out_format,
            "degraded": degraded,
        },
        description=f"{template.title()} report for case {resolved_case_id} "
        f"({final_format}, generated by 'report generate').",
    )
    click.echo(str(final_output_path))


@report.command("compare")
@click.option(
    "--case-a",
    type=click.Path(exists=True, file_okay=False, dir_okay=True),
    required=True,
    help="First case workspace directory (the primary/left case).",
)
@click.option(
    "--case-b",
    type=click.Path(exists=True, file_okay=False, dir_okay=True),
    required=True,
    help="Second case workspace directory (the right case).",
)
@click.option("--label-a", default=None, help="Display label for the left case.")
@click.option("--label-b", default=None, help="Display label for the right case.")
@click.option("--output", type=click.Path(dir_okay=False), required=False)
def compare(
    case_a: str,
    case_b: str,
    label_a: str | None,
    label_b: str | None,
    output: str | None,
) -> None:
    """Render a side-by-side comparison report over two case workspaces."""
    left_path = pathlib.Path(case_a)
    right_path = pathlib.Path(case_b)
    left_manifest = _resolve_manifest(left_path)
    right_manifest = _resolve_manifest(right_path)
    if not left_manifest:
        raise click.BadParameter("--case-a must point to a dfs case workspace")
    if not right_manifest:
        raise click.BadParameter("--case-b must point to a dfs case workspace")

    context = build_comparison_context(
        left_case_dir=left_path,
        right_case_dir=right_path,
        left_label=label_a,
        right_label=label_b,
    )
    output_path = (
        pathlib.Path(output)
        if output
        else _default_output(
            left_path,
            filename=f"comparison_{left_manifest.case_id}_vs_{right_manifest.case_id}.html",
        )
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    write_html_report(_template_path("executive"), context, output_path)
    _register_output(
        left_path,
        output_path=output_path,
        category="report-html",
        source_command="report compare",
        case_id=str(left_manifest.case_id),
        input_paths=[str(left_path), str(right_path)],
        metadata={
            "compared_case_id": str(right_manifest.case_id),
            "compared_case_dir": str(right_path),
            "format": "html",
        },
        description=(
            f"Side-by-side comparison report between case {left_manifest.case_id} "
            f"and case {right_manifest.case_id} (HTML)."
        ),
    )
    click.echo(str(output_path))


def _signature_failure_reason(signature: dict[str, Any]) -> str | None:
    """Name why a requested signature is missing, or ``None`` when it was made.

    ``sign_report_file`` answers ``signed`` / ``unavailable`` / ``error``; only the
    first is a signature. The document and its recorded ``signature_status`` are
    written before this is consulted, so refusing here changes the exit status a
    script reads and nothing about the trail.
    """
    if signature.get("status") == "signed":
        return None
    return str(
        signature.get("reason") or signature.get("error") or signature.get("status") or "unknown"
    )


@report.command("chain-of-custody")
@click.option("--case-id", required=False)
@click.option("--examiner", required=False)
@click.option("--evidence", multiple=True, type=click.Path(), required=False)
@click.option("--output", type=click.Path(dir_okay=False), required=False)
@click.option("--notes", default="")
@click.option("--format", "out_format", type=click.Choice(["text", "html"]), default="text")
@click.option("--sign", is_flag=True, default=False)
@click.option("--gpg-key-id", required=False)
@click.option(
    "--case-dir", type=click.Path(exists=True, file_okay=False, dir_okay=True), required=False
)
def chain_of_custody(
    case_id: str | None,
    examiner: str | None,
    evidence: tuple[str, ...],
    output: str | None,
    notes: str,
    out_format: str,
    sign: bool,
    gpg_key_id: str | None,
    case_dir: str | None,
) -> None:
    case_path = _case_path(case_dir)
    resolved_case_id = _resolve_case_id(case_id, case_path)
    resolved_examiner = _resolve_examiner(examiner, case_path)
    evidence_items = _manual_evidence(case_path, evidence) if evidence else None
    suffix = "html" if out_format == "html" else "txt"
    output_path = (
        pathlib.Path(output)
        if output
        else _default_output(case_path, filename=f"chain_of_custody_{resolved_case_id}.{suffix}")
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if case_path and evidence_items is None:
        # One inventory, used for both the payload and the rendered document: the
        # CLI used to build it twice, re-hashing every artifact for the same log.
        evidence_items = case_chain_of_custody_items(case_path)
    # One payload builder, shared with the TUI action and the bundle exporter;
    # the CLI used to reassemble the same call with its own resolved ids.
    payload = case_chain_of_custody_report(
        case_path,
        notes=notes or None,
        case_id=resolved_case_id,
        examiner=resolved_examiner,
        evidence=evidence_items or [],
    )
    if out_format == "html":
        write_html_report(
            _template_path("chain_of_custody"),
            {"report_title": "Chain of Custody", **payload},
            output_path,
        )
    else:
        output_path.write_text(
            generate_chain_of_custody(
                case_id=resolved_case_id,
                examiner=resolved_examiner,
                notes=notes or None,
                evidence=evidence_items or [],
            ),
            encoding="utf-8",
        )
    signature = (
        sign_report_file(output_path, key_id=gpg_key_id) if sign else {"status": "not-requested"}
    )

    _register_output(
        case_path,
        output_path=output_path,
        category="chain-of-custody",
        source_command="report chain-of-custody",
        case_id=resolved_case_id,
        metadata={
            "evidence_count": int(payload.get("entry_count", 0)),
            "format": out_format,
            "signature_status": signature.get("status"),
        },
        description=f"Chain-of-custody log for case {resolved_case_id} "
        f"({int(payload.get('entry_count', 0))} evidence entries).",
    )
    if case_path and signature.get("status") == "signed" and signature.get("signature_path"):
        _register_output(
            case_path,
            output_path=pathlib.Path(str(signature["signature_path"])),
            category="chain-of-custody-signature",
            source_command="report chain-of-custody",
            case_id=resolved_case_id,
            metadata={"signed_output": str(output_path)},
            description=f"GPG signature for the chain-of-custody report of case {resolved_case_id}.",
        )
    click.echo(str(output_path))
    signature_failure = _signature_failure_reason(signature) if sign else None
    if signature_failure is not None:
        click.echo(
            "report chain-of-custody: requested a signature but none was produced "
            f"({signature_failure})",
            err=True,
        )
        raise SystemExit(1)


@report.command("certify")
@click.option(
    "--case-dir",
    type=click.Path(exists=True, file_okay=False, dir_okay=True),
    required=True,
    help="Case workspace to certify.",
)
@click.option("--examiner", required=False, help="Examiner named on the certification.")
@click.option("--format", "out_format", type=click.Choice(["json", "text"]), default="json")
@click.option("--output", type=click.Path(dir_okay=False), required=False)
@click.option(
    "--window-start",
    required=False,
    help="ISO-8601 UTC instant the certified window starts (default: the case record).",
)
@click.option(
    "--window-end",
    required=False,
    help="ISO-8601 UTC instant the certified window ends (default: the case record).",
)
@click.option("--notes", default="")
@click.option("--sign", is_flag=True, default=False)
@click.option("--gpg-key-id", required=False)
@click.option(
    "--private-key",
    type=click.Path(exists=True, dir_okay=False),
    required=False,
    help="RSA private key for a detached signature instead of GPG.",
)
def certify(
    case_dir: str,
    examiner: str | None,
    out_format: str,
    output: str | None,
    window_start: str | None,
    window_end: str | None,
    notes: str,
    sign: bool,
    gpg_key_id: str | None,
    private_key: str | None,
) -> None:
    """Emit a FRE 902(14) certification of a case, and optionally sign it.

    The document names the examiner, the tool and its version, the UTC window
    the evidence was collected in, and one SHA-256 pair per artifact (recorded
    and re-read at export). It is written as canonical JSON, so a detached
    signature covers exactly the bytes an examiner keeps. The exit status is the
    case record's verdict: 0 verified, 2 tampering or an unreadable artifact, 1
    anything else that is not a verification.
    """
    case_path = pathlib.Path(case_dir)
    manifest = load_case_manifest(case_path)
    try:
        resolved_start = (
            parse_utc_instant(window_start, flag="--window-start") if window_start else None
        )
        resolved_end = parse_utc_instant(window_end, flag="--window-end") if window_end else None
        payload = case_certification_report(
            case_path,
            examiner=examiner,
            window_start_utc=resolved_start,
            window_end_utc=resolved_end,
            notes=notes or None,
        )
    except (ValueError, ReportingError) as exc:
        raise click.BadParameter(str(exc), param_hint="--window-start") from exc

    suffix = "json" if out_format == "json" else "txt"
    output_path = (
        pathlib.Path(output)
        if output
        else _default_output(case_path, filename=f"certification_{manifest.case_id}.{suffix}")
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if out_format == "json":
        output_path.write_bytes(canonical_json(payload))
    else:
        output_path.write_text(render_certification_text(payload), encoding="utf-8")

    signature = (
        sign_report_file(
            output_path,
            key_id=gpg_key_id,
            private_key_path=pathlib.Path(private_key) if private_key else None,
        )
        if sign
        else {"status": "not-requested"}
    )

    _register_output(
        case_path,
        output_path=output_path,
        category="certification",
        source_command="report certify",
        case_id=manifest.case_id,
        metadata={
            "format": out_format,
            "case_record_status": payload["verdict"]["case_record_status"],
            "artifact_count": len(payload["artifacts"]),
            "window": payload["window"],
            "digest": payload["digest"]["value"],
            "signature_status": signature.get("status"),
        },
        description=f"FRE 902(14) certification of case {manifest.case_id} "
        f"({len(payload['artifacts'])} artifacts, digest {payload['digest']['value'][:12]}).",
    )
    if case_path and signature.get("status") == "signed" and signature.get("signature_path"):
        _register_output(
            case_path,
            output_path=pathlib.Path(str(signature["signature_path"])),
            category="certification-signature",
            source_command="report certify",
            case_id=manifest.case_id,
            metadata={"signed_output": str(output_path)},
            description=f"Detached signature for the certification of case {manifest.case_id}.",
        )
    click.echo(str(output_path))

    code = certification_exit_status(payload)
    if code:
        click.echo(
            f"case record: {payload['verdict']['case_record_status']} — "
            f"{payload['verdict']['advisory']}",
            err=True,
        )
    # A missing signature is "not a verification", so it exits 1; a broken case
    # record keeps its own code (2 for tampering), which outranks it.
    signature_failure = _signature_failure_reason(signature) if sign else None
    if signature_failure is not None:
        click.echo(
            f"report certify: requested a signature but none was produced ({signature_failure})",
            err=True,
        )
    if code or signature_failure is not None:
        raise SystemExit(code or 1)


@report.command("integrity")
@click.option(
    "--case-dir", type=click.Path(exists=True, file_okay=False, dir_okay=True), required=True
)
@click.option("--format", "out_format", type=click.Choice(["json", "text"]), default="json")
@click.option("--output", type=click.Path(dir_okay=False), required=False)
@click.option(
    "--check",
    "check_only",
    is_flag=True,
    default=False,
    help="Print the verdict and exit non-zero unless the case record is verified.",
)
def integrity(case_dir: str, out_format: str, output: str | None, check_only: bool) -> None:
    case_path = pathlib.Path(case_dir)
    manifest = load_case_manifest(case_path)
    report_payload = case_integrity_report(case_path)
    if check_only:
        # A gate needs an exit status, not a word inside a file (scan F-8). Nothing is
        # written or registered here: verifying a case must not change the inventory
        # it verifies. 0 only for a verified record, 2 for tampering or an unreadable
        # artifact, 1 for anything else that is not verified.
        verdict = str(report_payload.get("case_record_status") or "unknown")
        code = 0 if verdict == "verified" else 2 if verdict == "invalid" else 1
        click.echo(f"case record: {verdict}", err=bool(code))
        if code:
            click.echo(f"advisory: {report_payload.get('advisory')}", err=True)
        raise SystemExit(code)
    suffix = "json" if out_format == "json" else "txt"
    output_path = (
        pathlib.Path(output)
        if output
        else _default_output(case_path, filename=f"integrity_{manifest.case_id}.{suffix}")
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if out_format == "json":
        export_json(report_payload, output_path)
    else:
        output_path.write_text(_render_integrity_text(report_payload), encoding="utf-8")

    _register_output(
        case_path,
        output_path=output_path,
        category="report-integrity",
        source_command="report integrity",
        case_id=manifest.case_id,
        metadata={"format": out_format},
        description=f"Integrity verification report for case {manifest.case_id} "
        f"(recorded vs current SHA-256 comparison).",
    )
    click.echo(str(output_path))
