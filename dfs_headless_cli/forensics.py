from __future__ import annotations

import dataclasses
import datetime
import json
import pathlib
import re
from typing import Any

import click
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn

from dfs.core.case import case_output_path, find_case_artifact, register_case_artifact
from dfs.core.cli_instrumentation import DfsGroup
from dfs.core.cli_types import READABLE_FILE
from dfs.core.output import console
from dfs.core.serialize import write_json
from dfs.modules.forensics.aleapp_compat import looks_like_aleapp_output
from dfs.modules.forensics.artifacts import parse_forensics_directory
from dfs.modules.forensics.carving import carve_deleted_files
from dfs.modules.forensics.correlation import correlate_artifacts_json_blobs
from dfs.modules.forensics.parsers import decode_protobuf_file
from dfs.modules.forensics.recovery import recover_deleted_records
from dfs.modules.forensics.snapshot import create_snapshot
from dfs.modules.forensics.sqlite_analyzer import analyze_sqlite
from dfs.modules.forensics.timeline import DEFAULT_MAX_EVENTS, build_timeline_report


@click.group(
    help="Forensic workflows: snapshotting, SQLite analysis, timeline building.", cls=DfsGroup
)
def forensics() -> None:
    pass


def _register_forensics_output(
    *,
    case_dir: pathlib.Path | None,
    output: pathlib.Path,
    category: str,
    source_command: str,
    device_serial: str | None = None,
    input_paths: list[str] | None = None,
    parent_artifact_ids: list[str] | None = None,
    metadata: dict[str, object] | None = None,
) -> None:
    if case_dir is None:
        return
    register_case_artifact(
        case_dir=case_dir,
        path=output,
        category=category,
        source_command=source_command,
        device_serial=device_serial,
        input_paths=input_paths,
        parent_artifact_ids=parent_artifact_ids,
        metadata=metadata,
    )


def _resolve_forensics_output(
    output: pathlib.Path | None, case_dir: pathlib.Path | None, *, area: str, filename: str
) -> tuple[pathlib.Path | None, bool]:
    if output is not None:
        return output, False
    if case_dir is None:
        return None, False
    return case_output_path(case_dir, area=area, filename=filename), True


def _parent_artifact_ids(case_dir: pathlib.Path | None, input_paths: list[str]) -> list[str] | None:
    if case_dir is None:
        return None
    out: list[str] = []
    for input_path in input_paths:
        artifact = find_case_artifact(case_dir, path=pathlib.Path(input_path))
        if artifact is not None and artifact.artifact_id not in out:
            out.append(artifact.artifact_id)
    return out or None


@forensics.command("snapshot")
@click.option("-s", "--serial", required=True)
@click.option("--full", is_flag=True, default=False)
@click.option("--path", "paths", multiple=True)
@click.option("--encrypt", is_flag=True, default=False)
@click.option("--output", type=click.Path(dir_okay=False, path_type=pathlib.Path))
@click.option("--case-dir", type=click.Path(file_okay=False, exists=True, path_type=pathlib.Path))
@click.pass_obj
def snapshot_cmd(
    app: Any,
    serial: str,
    full: bool,
    paths: tuple[str, ...],
    encrypt: bool,
    output: pathlib.Path | None,
    case_dir: pathlib.Path | None,
) -> None:
    output, _derived = _resolve_forensics_output(
        output, case_dir, area="evidence", filename=f"snapshot_{serial}.tar"
    )
    if output is None:
        raise click.ClickException("Either --output or --case-dir is required")
    with Progress(
        SpinnerColumn(), BarColumn(), TextColumn("{task.description}"), transient=True
    ) as progress:
        task = progress.add_task(description="Creating snapshot", total=None)

        def _on_progress(event: dict[str, Any]) -> None:
            progress.update(task, description=str(event.get("message") or "Creating snapshot"))

        out = create_snapshot(
            app.devices,
            serial,
            output_path=output,
            paths=list(paths),
            full=full,
            encrypt=encrypt,
            progress_callback=_on_progress,
        )
    _register_forensics_output(
        case_dir=case_dir,
        output=out,
        category="forensics-snapshot",
        source_command="forensics snapshot",
        device_serial=serial,
        input_paths=list(paths),
        metadata={"full": full, "encrypt": encrypt},
    )
    snapshot_artifact = find_case_artifact(case_dir, path=out) if case_dir is not None else None
    meta_path = output.with_suffix(output.suffix + ".meta.json")
    if meta_path.exists():
        _register_forensics_output(
            case_dir=case_dir,
            output=meta_path,
            category="forensics-snapshot-meta",
            source_command="forensics snapshot",
            device_serial=serial,
            input_paths=list(paths),
            parent_artifact_ids=[snapshot_artifact.artifact_id] if snapshot_artifact else None,
            metadata={"full": full, "encrypt": encrypt},
        )
    key_path = output.with_suffix(output.suffix + ".key")
    if key_path.exists():
        _register_forensics_output(
            case_dir=case_dir,
            output=key_path,
            category="forensics-snapshot-key",
            source_command="forensics snapshot",
            device_serial=serial,
            input_paths=list(paths),
            parent_artifact_ids=[snapshot_artifact.artifact_id] if snapshot_artifact else None,
            metadata={"full": full, "encrypt": encrypt},
        )
    console.print(str(out))


def _journal_mode_line(pragma: dict[str, Any]) -> str | None:
    """Name a disagreement between the file header and the opened copy, or ``None``.

    The analysis reads a private, read-only copy, so ``PRAGMA journal_mode``
    answers the mode of that connection: every rollback mode — ``delete``,
    ``truncate``, ``persist``, ``off`` — is one answer to it, and a WAL database
    whose ``-wal`` was checkpointed away on clean close is indistinguishable from
    a rollback one unless the header is read. When the two disagree, the one line
    a human reads must say so rather than pass the copy's mode off as the file's.
    """
    header_mode = pragma.get("header_journal_mode")
    connection_mode = pragma.get("journal_mode")
    if not header_mode or not connection_mode:
        return None
    if (str(connection_mode).lower() == "wal") == (header_mode == "wal"):
        return None
    # One sentence that fits a narrow console, because a wrapped fact is skimmed.
    return (
        f"Journal mode: header says {header_mode} "
        f"(write {pragma.get('write_version')}, read {pragma.get('read_version')}); "
        f"opened copy says {connection_mode}"
    )


@forensics.command("sqlite")
@click.argument("path", type=READABLE_FILE)
@click.option("--output", type=click.Path(dir_okay=False, path_type=pathlib.Path))
@click.option("--case-dir", type=click.Path(file_okay=False, exists=True, path_type=pathlib.Path))
@click.option(
    "--deep",
    is_flag=True,
    help="Scan every table for exact row counts and read the whole file for the "
    "integrity check. Off by default: on a multi-gigabyte database the scan is "
    "minutes of reads for display-only numbers.",
)
def sqlite_cmd(
    path: pathlib.Path,
    output: pathlib.Path | None,
    deep: bool,
    case_dir: pathlib.Path | None,
) -> None:
    analysis = analyze_sqlite(path, deep=True, count_rows=True) if deep else analyze_sqlite(path)
    payload = dataclasses.asdict(analysis)
    # A capped table list must say so on the text surface too: the JSON carries
    # ``truncated``/``hidden_count``, and a human reading the console line above
    # it must not take the visible count for the total.
    summary = analysis.summary
    hidden_count = int(summary.get("hidden_count") or 0)
    if summary.get("truncated"):
        console.print(
            f"Table list truncated: showing {len(analysis.tables)} of "
            f"{len(analysis.tables) + hidden_count} tables "
            f"({hidden_count} omitted)"
        )
    mode_line = _journal_mode_line(analysis.pragma)
    if mode_line:
        console.print(mode_line)
    output, derived = _resolve_forensics_output(
        output, case_dir, area="derived", filename=f"sqlite_{path.stem}.json"
    )
    if output:
        write_json(output, payload)
        input_paths = [str(path)]
        _register_forensics_output(
            case_dir=case_dir,
            output=output,
            category="forensics-sqlite-analysis",
            source_command="forensics sqlite",
            input_paths=input_paths,
            parent_artifact_ids=_parent_artifact_ids(case_dir, input_paths),
            metadata={
                "table_count": len(analysis.tables),
                "truncated": bool(summary.get("truncated")),
                "hidden_count": hidden_count,
                "object_count": len(analysis.objects),
            },
        )
        if derived:
            console.print(str(output))
        return
    if not deep:
        console.print("Integrity check: not run (pass --deep)")
    console.print_json(json.dumps(payload))


def _parse_timeline_instant(text: str, *, param: str) -> int:
    """Read a timeline bound as epoch milliseconds or an ISO-8601 instant.

    An ISO-8601 value without an offset is read as UTC, and the command prints the
    resolved bounds so that assumption is visible rather than implied.

    Raises:
        click.BadParameter: If the text is neither an integer nor ISO-8601.
    """
    raw = text.strip()
    if re.fullmatch(r"[+-]?\d+", raw):
        return int(raw)
    candidate = f"{raw[:-1]}+00:00" if raw[-1:] in {"Z", "z"} else raw
    try:
        parsed = datetime.datetime.fromisoformat(candidate)
    except ValueError as exc:
        raise click.BadParameter(
            "expected epoch milliseconds or an ISO-8601 instant, e.g. 2024-01-31T09:00:00Z",
            param_hint=param,
        ) from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=datetime.UTC)
    return int(parsed.timestamp() * 1000)


def _format_timeline_instant(epoch_ms: int) -> str:
    return datetime.datetime.fromtimestamp(epoch_ms // 1000, tz=datetime.UTC).strftime(
        "%Y-%m-%d %H:%M:%S UTC"
    )


def _timeline_window_line(payload: dict[str, Any]) -> str:
    """Name the window in resolved instants, so no timezone guess stays implicit."""
    since_ms = payload.get("since_ms")
    until_ms = payload.get("until_ms")
    since_text = _format_timeline_instant(int(since_ms)) if since_ms is not None else None
    until_text = _format_timeline_instant(int(until_ms)) if until_ms is not None else None
    if since_text is None and until_text is None:
        span = "no bound"
    elif since_text is None:
        span = f"up to {until_text}"
    elif until_text is None:
        span = f"{since_text} onward"
    else:
        span = f"{since_text} to {until_text}"
    return (
        f"Timeline window: {span}; {payload.get('out_of_window_count', 0)} of "
        f"{payload.get('total_event_count', 0)} events fall outside it"
    )


@forensics.command("timeline")
@click.option(
    "--max-events",
    type=click.IntRange(min=1),
    default=DEFAULT_MAX_EVENTS,
    show_default=True,
    help="Return at most this many events, keeping the newest; the payload reports the rest.",
)
@click.option(
    "--since",
    default=None,
    help="Lower bound of the window: epoch milliseconds or ISO-8601 "
    "(no offset is read as UTC). Inclusive.",
)
@click.option(
    "--until",
    default=None,
    help="Upper bound of the window: epoch milliseconds or ISO-8601 "
    "(no offset is read as UTC). Inclusive.",
)
@click.option("--sms", type=READABLE_FILE)
@click.option("--call-logs", type=READABLE_FILE)
@click.option("--browser", type=READABLE_FILE)
@click.option("--messaging", type=READABLE_FILE)
@click.option("--media", type=READABLE_FILE)
@click.option("--location", type=READABLE_FILE)
@click.option("--parsed-artifacts", type=READABLE_FILE)
@click.option("--output", type=click.Path(dir_okay=False, path_type=pathlib.Path))
@click.option("--case-dir", type=click.Path(file_okay=False, exists=True, path_type=pathlib.Path))
def timeline_cmd(
    max_events: int,
    since: str | None,
    until: str | None,
    sms: pathlib.Path | None,
    call_logs: pathlib.Path | None,
    browser: pathlib.Path | None,
    messaging: pathlib.Path | None,
    media: pathlib.Path | None,
    location: pathlib.Path | None,
    parsed_artifacts: pathlib.Path | None,
    output: pathlib.Path | None,
    case_dir: pathlib.Path | None,
) -> None:
    since_ms = _parse_timeline_instant(since, param="--since") if since else None
    until_ms = _parse_timeline_instant(until, param="--until") if until else None
    if since_ms is not None and until_ms is not None and since_ms > until_ms:
        raise click.UsageError("--since must not be later than --until")
    payload = build_timeline_report(
        sms_path=sms,
        call_logs_path=call_logs,
        browser_path=browser,
        messaging_path=messaging,
        media_path=media,
        location_path=location,
        parsed_artifacts_path=parsed_artifacts,
        case_dir=case_dir,
        max_events=max_events,
        since_ms=since_ms,
        until_ms=until_ms,
    )
    failed_sources = sum(1 for row in payload.get("sources", []) if row.get("status") == "failed")
    if failed_sources or payload.get("manifest_error"):
        console.print(
            f"Timeline incomplete: {failed_sources} failed source(s)"
            + (
                f"; manifest error: {payload['manifest_error']}"
                if payload.get("manifest_error")
                else ""
            )
        )
    if since_ms is not None or until_ms is not None:
        console.print(_timeline_window_line(payload))
    if payload.get("truncated"):
        console.print(
            f"Timeline truncated: showing the newest {payload.get('event_count')} of "
            f"{payload.get('total_event_count')} events "
            f"({payload.get('hidden_count')} oldest omitted)"
        )
    if payload.get("undated_truncated"):
        console.print(
            f"Undated items truncated: showing {len(payload.get('undated_items') or [])} of "
            f"{payload.get('undated_item_count')} items "
            f"({payload.get('undated_hidden_count')} omitted)"
        )
    # A media time parsed from the file name looks like any other event time on
    # the page, so the run says how many were inferred (F-2, 2026-11-05 scan).
    inferred = int((payload.get("summary") or {}).get("inferred_ts_count") or 0)
    if inferred:
        console.print(
            f"Timestamps inferred from media file names: {inferred} of "
            f"{payload.get('event_count')} event(s)"
        )
    output, derived = _resolve_forensics_output(
        output, case_dir, area="derived", filename="timeline.json"
    )
    if output:
        write_json(output, payload)
        inputs = [
            item["path"]
            for item in payload.get("sources", [])
            if isinstance(item, dict) and item.get("path")
        ]
        _register_forensics_output(
            case_dir=case_dir,
            output=output,
            category="forensics-timeline",
            source_command="forensics timeline",
            input_paths=inputs,
            parent_artifact_ids=_parent_artifact_ids(case_dir, inputs),
            metadata={
                "event_count": payload.get("event_count", 0),
                "source_count": len(payload.get("sources", [])),
                "failed_source_count": failed_sources,
                "manifest_error": payload.get("manifest_error"),
                "truncated": payload.get("truncated", False),
                "hidden_count": payload.get("hidden_count", 0),
                "since_ms": payload.get("since_ms"),
                "until_ms": payload.get("until_ms"),
                "out_of_window_count": payload.get("out_of_window_count", 0),
                "undated_truncated": payload.get("undated_truncated", False),
                "undated_hidden_count": payload.get("undated_hidden_count", 0),
            },
        )
        if derived:
            console.print(str(output))
        return
    console.print_json(json.dumps(payload))


@forensics.command("parse")
@click.option(
    "--aleapp",
    "aleapp_dir",
    type=click.Path(file_okay=False, path_type=pathlib.Path),
    required=False,
)
@click.option(
    "--input-dir", type=click.Path(file_okay=False, path_type=pathlib.Path), required=False
)
@click.option("--output", type=click.Path(dir_okay=False, path_type=pathlib.Path))
@click.option("--case-dir", type=click.Path(file_okay=False, exists=True, path_type=pathlib.Path))
def parse_cmd(
    aleapp_dir: pathlib.Path | None,
    input_dir: pathlib.Path | None,
    output: pathlib.Path | None,
    case_dir: pathlib.Path | None,
) -> None:
    source_dir = input_dir or aleapp_dir
    if source_dir is None:
        raise click.ClickException("Either --aleapp or --input-dir is required")
    payload = dataclasses.asdict(parse_forensics_directory(source_dir))
    summary = payload.get("summary", {})
    console.print(
        f"Parsed {summary.get('artifact_count', 0)} artifact groups; "
        f"{len(summary.get('failed_files') or [])} failed file(s)"
        + (
            f"; scan capped (limits: {summary.get('scan_caps')})"
            if summary.get("truncated_scan")
            else ""
        )
    )
    output, derived = _resolve_forensics_output(
        output, case_dir, area="derived", filename="parsed_artifacts.json"
    )
    if output:
        write_json(output, payload)
        inputs = [str(source_dir)] + [
            item["source_file"] for item in payload.get("artifacts", []) if isinstance(item, dict)
        ]
        _register_forensics_output(
            case_dir=case_dir,
            output=output,
            category="forensics-parse",
            source_command="forensics parse",
            input_paths=inputs,
            parent_artifact_ids=_parent_artifact_ids(case_dir, inputs),
            metadata={
                "artifact_count": summary.get("artifact_count", 0),
                "protobuf_count": summary.get("protobuf_count", 0),
                "failed_files": summary.get("failed_files", []),
                "truncated_scan": summary.get("truncated_scan", False),
                "scan_caps": summary.get("scan_caps", {}),
            },
        )
        if derived:
            console.print(str(output))
        return
    console.print_json(json.dumps(payload))


@forensics.command("import-aleapp")
@click.argument("input_dir", type=click.Path(file_okay=False, path_type=pathlib.Path))
@click.option("--output", type=click.Path(dir_okay=False, path_type=pathlib.Path))
@click.option("--case-dir", type=click.Path(file_okay=False, exists=True, path_type=pathlib.Path))
def import_aleapp_cmd(
    input_dir: pathlib.Path, output: pathlib.Path | None, case_dir: pathlib.Path | None
) -> None:
    if not looks_like_aleapp_output(input_dir):
        raise click.ClickException("Directory does not look like ALEAPP output")
    payload = dataclasses.asdict(parse_forensics_directory(input_dir))
    output, derived = _resolve_forensics_output(
        output, case_dir, area="derived", filename="aleapp_import.json"
    )
    if output:
        write_json(output, payload)
        inputs = [str(input_dir)]
        _register_forensics_output(
            case_dir=case_dir,
            output=output,
            category="forensics-aleapp-import",
            source_command="forensics import-aleapp",
            input_paths=inputs,
            parent_artifact_ids=_parent_artifact_ids(case_dir, inputs),
            metadata={
                "artifact_count": payload.get("summary", {}).get("artifact_count", 0),
                "aleapp_imported_count": payload.get("summary", {}).get("aleapp_imported_count", 0),
            },
        )
        if derived:
            console.print(str(output))
        return
    console.print_json(json.dumps(payload))


@forensics.command("decode-protobuf")
@click.argument("path", type=READABLE_FILE)
@click.option("--output", type=click.Path(dir_okay=False, path_type=pathlib.Path))
@click.option("--case-dir", type=click.Path(file_okay=False, exists=True, path_type=pathlib.Path))
def decode_protobuf_cmd(
    path: pathlib.Path, output: pathlib.Path | None, case_dir: pathlib.Path | None
) -> None:
    payload = decode_protobuf_file(path)
    if payload is None:
        raise click.ClickException("Input does not appear to contain a decodable protobuf message")
    output, derived = _resolve_forensics_output(
        output, case_dir, area="derived", filename=f"protobuf_{path.stem}.json"
    )
    if output:
        write_json(output, payload)
        input_paths = [str(path)]
        _register_forensics_output(
            case_dir=case_dir,
            output=output,
            category="forensics-protobuf",
            source_command="forensics decode-protobuf",
            input_paths=input_paths,
            parent_artifact_ids=_parent_artifact_ids(case_dir, input_paths),
            metadata={
                "message_count": payload.get("message_count", 0),
                "field_count": payload.get("field_count", 0),
                "nested_message_count": payload.get("nested_message_count", 0),
            },
        )
        if derived:
            console.print(str(output))
        return
    console.print_json(json.dumps(payload))


@forensics.command("correlate")
@click.option("--input", "inputs", multiple=True, type=READABLE_FILE, required=True)
@click.option("--output", type=click.Path(dir_okay=False, path_type=pathlib.Path))
@click.option("--case-dir", type=click.Path(file_okay=False, exists=True, path_type=pathlib.Path))
def correlate_cmd(
    inputs: tuple[pathlib.Path, ...], output: pathlib.Path | None, case_dir: pathlib.Path | None
) -> None:
    blobs = [p.read_text(encoding="utf-8") for p in inputs]
    payload = correlate_artifacts_json_blobs(blobs)
    output, derived = _resolve_forensics_output(
        output, case_dir, area="derived", filename="correlation.json"
    )
    if output:
        write_json(output, payload)
        input_paths = [str(p) for p in inputs]
        _register_forensics_output(
            case_dir=case_dir,
            output=output,
            category="forensics-correlation",
            source_command="forensics correlate",
            input_paths=input_paths,
            parent_artifact_ids=_parent_artifact_ids(case_dir, input_paths),
            metadata={"input_count": len(inputs)},
        )
        if derived:
            console.print(str(output))
        return
    console.print_json(json.dumps(payload))


def _warn_if_truncated(payload: dict[str, Any]) -> None:
    """Say the scan stopped at the budget, so a partial run is never read as whole."""
    if not payload.get("truncated"):
        return
    console.print(
        f"Scan truncated: examined {payload.get('scanned_bytes')} of "
        f"{payload.get('size_bytes')} bytes (budget {payload.get('budget_bytes')}); "
        "later bytes were not scanned"
    )


def _warn_if_fragment_capped(payload: dict[str, Any]) -> None:
    """Say the scan stopped at the fragment cap, so a sample is not a census.

    ``truncated`` is the byte budget's answer, and it stays false when the cap is
    what stopped the scan — which is exactly why the cap needs its own sentence.
    """
    if not payload.get("fragment_cap_reached"):
        return
    console.print(
        f"Fragment cap: stopped at --max-fragments {payload.get('max_fragments')}; "
        "fragments returned are a sample"
    )


def _describe_wal_sequence(payload: dict[str, Any]) -> str | None:
    """The WAL's transactions in order, with the frame range of each.

    CFTT SFT-08 asks a tool to report the *sequence of transactions*, and a
    frame list is not that: the frames of one commit are indistinguishable from
    the next without the commit marker. The ranges below are that marker grouped;
    a trailing range marked "never committed" is frames past the last commit,
    which is work the log never finished writing.

    A WAL that failed validation and a WAL with no transactions used to read as
    the same silence. They are different answers, so the unread case is printed
    with its reason and no transaction count is invented.
    """
    summary = payload.get("summary") or {}
    status = str(summary.get("wal_status") or "absent")
    transactions = payload.get("wal_transactions") or []
    if status == "absent":
        return None
    if status in {"failed", "partial"}:
        text = f"WAL: not fully read — {summary.get('wal_error') or 'the log failed validation'}"
        if transactions:
            text += (
                f"; {len(transactions)} transaction(s) before frame "
                f"{summary.get('wal_parse_stopped_at_frame')} kept"
            )
        return text
    if not transactions:
        return "WAL: read, no transactions"
    committed = [transaction for transaction in transactions if transaction.get("committed")]
    uncommitted = [transaction for transaction in transactions if not transaction.get("committed")]
    spans = [_frame_span(transaction) for transaction in committed[:5]]
    if len(committed) > 5:
        spans.append(f"{len(committed) - 5} more committed")
    count = "transaction" if len(transactions) == 1 else "transactions"
    text = f"WAL: {len(transactions)} {count} ({len(committed)} committed)"
    if spans:
        text += ": " + ", ".join(spans)
    for transaction in uncommitted[:5]:
        text += f"; {_frame_span(transaction)} never committed"
    return text


def _frame_span(transaction: dict[str, Any]) -> str:
    first, last = transaction["first_frame"], transaction["last_frame"]
    return f"frame {first}" if first == last else f"frames {first}-{last}"


@forensics.command("recover")
@click.argument("db_path", type=READABLE_FILE)
@click.option(
    "--max-fragments",
    type=click.IntRange(min=1),
    default=500,
    show_default=True,
    help="Stop after this many unique fragments.",
)
@click.option(
    "--max-bytes",
    type=click.IntRange(min=1),
    default=None,
    help="Scan at most this many bytes of each evidence file; truncation is reported.",
)
@click.option("--output", type=click.Path(dir_okay=False, path_type=pathlib.Path))
@click.option("--case-dir", type=click.Path(file_okay=False, exists=True, path_type=pathlib.Path))
def recover_cmd(
    db_path: pathlib.Path,
    max_fragments: int,
    max_bytes: int | None,
    output: pathlib.Path | None,
    case_dir: pathlib.Path | None,
) -> None:
    payload = recover_deleted_records(db_path, max_fragments=max_fragments, max_bytes=max_bytes)
    _warn_if_truncated(payload.get("summary", {}))
    _warn_if_fragment_capped(payload.get("summary", {}))
    wal_sequence = _describe_wal_sequence(payload)
    if wal_sequence:
        console.print(wal_sequence)
    output, derived = _resolve_forensics_output(
        output, case_dir, area="derived", filename=f"recovered_{db_path.stem}.json"
    )
    if output:
        write_json(output, payload)
        input_paths = [str(db_path)]
        _register_forensics_output(
            case_dir=case_dir,
            output=output,
            category="forensics-recovery",
            source_command="forensics recover",
            input_paths=input_paths,
            parent_artifact_ids=_parent_artifact_ids(case_dir, input_paths),
            metadata={
                "fragment_count": len(payload.get("fragments", [])),
                "high_confidence_count": payload.get("summary", {}).get("high_confidence_count", 0),
                "scanned_bytes": payload.get("summary", {}).get("scanned_bytes", 0),
                "truncated": payload.get("summary", {}).get("truncated", False),
                "max_fragments": payload.get("summary", {}).get("max_fragments"),
                "fragment_cap_reached": payload.get("summary", {}).get(
                    "fragment_cap_reached", False
                ),
                "wal_transaction_count": payload.get("summary", {}).get("wal_transaction_count", 0),
                "wal_committed_transaction_count": payload.get("summary", {}).get(
                    "wal_committed_transaction_count", 0
                ),
            },
        )
        if derived:
            console.print(str(output))
        return
    console.print_json(json.dumps(payload))


@forensics.command("carve")
@click.argument("input_path", type=READABLE_FILE)
@click.option(
    "--output-dir", type=click.Path(file_okay=False, path_type=pathlib.Path), required=True
)
@click.option(
    "--source", type=click.Choice(["auto", "image", "sqlite"], case_sensitive=False), default="auto"
)
@click.option("--max-matches", type=int, default=25, show_default=True)
@click.option(
    "--max-bytes",
    type=click.IntRange(min=1),
    default=None,
    help="Scan at most this many bytes of the image; truncation is reported.",
)
@click.option("--case-dir", type=click.Path(file_okay=False, exists=True, path_type=pathlib.Path))
def carve_cmd(
    input_path: pathlib.Path,
    output_dir: pathlib.Path,
    source: str,
    max_matches: int,
    max_bytes: int | None,
    case_dir: pathlib.Path | None,
) -> None:
    payload = carve_deleted_files(
        input_path,
        output_dir,
        source=source.lower(),
        max_matches=max_matches,
        max_bytes=max_bytes,
    )
    _warn_if_truncated(payload)
    summary_path, derived = _resolve_forensics_output(
        output_dir / f"carve_{input_path.stem}.json",
        case_dir,
        area="derived",
        filename=f"carve_{input_path.stem}.json",
    )
    if summary_path:
        write_json(summary_path, payload)
        input_paths = [str(input_path)]
        _register_forensics_output(
            case_dir=case_dir,
            output=summary_path,
            category="forensics-carve",
            source_command="forensics carve",
            input_paths=input_paths,
            parent_artifact_ids=_parent_artifact_ids(case_dir, input_paths),
            metadata={
                "carved_count": payload.get("carved_count", 0),
                "source": source.lower(),
                "scanned_bytes": payload.get("scanned_bytes", 0),
                "truncated": payload.get("truncated", False),
            },
        )
        # The carved bytes are the evidence an examiner opens; registering only
        # the summary left them out of the manifest, and so out of every bundle.
        summary_artifact = (
            find_case_artifact(case_dir, path=summary_path) if case_dir is not None else None
        )
        for carved_entry in payload.get("carved") or []:
            carved_path = carved_entry.get("path")
            if not isinstance(carved_path, str) or not carved_path:
                continue
            _register_forensics_output(
                case_dir=case_dir,
                output=pathlib.Path(carved_path),
                category="forensics-carve-output",
                source_command="forensics carve",
                input_paths=input_paths,
                parent_artifact_ids=[summary_artifact.artifact_id] if summary_artifact else None,
                metadata={
                    "kind": carved_entry.get("kind"),
                    "size_bytes": carved_entry.get("size_bytes"),
                    "offset": carved_entry.get("offset"),
                },
            )
        if derived:
            console.print(str(summary_path))
        return
    console.print_json(json.dumps(payload))
