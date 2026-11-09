from __future__ import annotations

import dataclasses
import datetime as dt
import json
import pathlib
import sqlite3
import threading
import zipfile
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from dfs import branding
from dfs.core._case_artifacts import (
    _artifact_filter_payload,
    _select_case_artifacts,
    artifact_is_inside_case,
)
from dfs.core._case_common import (
    _manifest_path,
    _normalize_case_path,
    _utc_now,
    load_case_manifest,
)
from dfs.core._case_jobs import _job_resumable_status, _job_summary_payload
from dfs.core._case_models import CaseArtifact
from dfs.core._case_runtime import _runtime_session_summary_payload
from dfs.core._case_store import CaseStore, verify_event_chain
from dfs.core.exceptions import ExportCancelled, ReportingError
from dfs.core.hashing import sha256_file
from dfs.modules.reporting.certification import build_certification_payload
from dfs.modules.reporting.chain_of_custody import (
    EvidenceItem,
    build_chain_of_custody_payload,
    generate_chain_of_custody,
)


def summarize_case_manifest(
    case_dir: pathlib.Path,
    *,
    categories: list[str] | tuple[str, ...] | None = None,
    exclude_categories: list[str] | tuple[str, ...] | None = None,
    source_commands: list[str] | tuple[str, ...] | None = None,
    device_serials: list[str] | tuple[str, ...] | None = None,
    _manifest: Any | None = None,
    _artifacts: Sequence[CaseArtifact] | None = None,
) -> dict[str, Any]:
    manifest = _manifest or load_case_manifest(case_dir)
    artifacts = (
        list(_artifacts)
        if _artifacts is not None
        else _select_case_artifacts(
            manifest,
            categories=categories,
            exclude_categories=exclude_categories,
            source_commands=source_commands,
            device_serials=device_serials,
        )
    )
    artifact_ids = {artifact.artifact_id for artifact in artifacts}
    category_counts = Counter(artifact.category for artifact in artifacts)
    command_counts = Counter(artifact.source_command for artifact in artifacts)
    device_counts = Counter(artifact.device_serial or "unknown" for artifact in artifacts)
    linked_artifacts = sum(
        1
        for artifact in artifacts
        if any(parent_id in artifact_ids for parent_id in artifact.parent_artifact_ids)
    )
    root_artifacts = len(artifacts) - linked_artifacts
    external_inputs = sum(
        1
        for artifact in artifacts
        if artifact.input_paths
        and not any(parent_id in artifact_ids for parent_id in artifact.parent_artifact_ids)
    )
    parent_edges = sum(
        sum(1 for parent_id in artifact.parent_artifact_ids if parent_id in artifact_ids)
        for artifact in artifacts
    )

    def _rows(counter: Counter[str]) -> list[dict[str, Any]]:
        return [
            {"name": name, "count": count}
            for name, count in sorted(counter.items(), key=lambda item: (-item[1], item[0]))
        ]

    jobs_by_status = Counter(job.status for job in manifest.jobs)
    jobs_by_workflow = Counter(job.workflow_kind for job in manifest.jobs)
    recent_jobs = sorted(manifest.jobs, key=lambda item: item.updated_at_utc, reverse=True)[:5]
    runtime_by_status = Counter(session.status for session in manifest.runtime_sessions)
    runtime_by_kind = Counter(session.session_kind for session in manifest.runtime_sessions)
    recent_runtime_sessions = sorted(
        manifest.runtime_sessions,
        key=lambda item: item.updated_at_utc,
        reverse=True,
    )[:5]

    return {
        "case_dir": str(case_dir),
        "case_id": manifest.case_id,
        "title": manifest.title,
        "examiner": manifest.examiner,
        "created_at_utc": manifest.created_at_utc,
        "updated_at_utc": manifest.updated_at_utc,
        "schema_version": manifest.schema_version,
        "workspace_root": manifest.workspace_root,
        "target_serials": manifest.target_serials,
        "artifact_count": len(artifacts),
        "total_artifact_count": len(manifest.artifacts),
        "artifacts_by_category": _rows(category_counts),
        "artifacts_by_source_command": _rows(command_counts),
        "artifacts_by_device_serial": _rows(device_counts),
        "filters": _artifact_filter_payload(
            categories=categories,
            exclude_categories=exclude_categories,
            source_commands=source_commands,
            device_serials=device_serials,
        ),
        "lineage": {
            "root_artifacts": root_artifacts,
            "linked_artifacts": linked_artifacts,
            "parent_edges": parent_edges,
            "artifacts_with_external_inputs": external_inputs,
        },
        "jobs": {
            "total": len(manifest.jobs),
            "running": jobs_by_status.get("running", 0),
            "succeeded": jobs_by_status.get("succeeded", 0),
            "partial": jobs_by_status.get("partial", 0),
            "failed": jobs_by_status.get("failed", 0),
            "cancelled": jobs_by_status.get("cancelled", 0),
            "resumable": sum(1 for job in manifest.jobs if _job_resumable_status(job)),
            "by_workflow": _rows(jobs_by_workflow),
        },
        "recent_jobs": [_job_summary_payload(job) for job in recent_jobs],
        "runtime_sessions": {
            "total": len(manifest.runtime_sessions),
            "active": runtime_by_status.get("active", 0),
            "reconnecting": runtime_by_status.get("reconnecting", 0),
            "stopped": runtime_by_status.get("stopped", 0),
            "failed": runtime_by_status.get("failed", 0),
            "by_kind": _rows(runtime_by_kind),
        },
        "recent_runtime_sessions": [
            _runtime_session_summary_payload(session) for session in recent_runtime_sessions
        ],
    }


def _resolve_case_artifact_path(case_dir: pathlib.Path, artifact: CaseArtifact) -> pathlib.Path:
    path = pathlib.Path(artifact.path)
    return path if path.is_absolute() else (case_dir / artifact.path)


def _stored_outside_case(case_dir: pathlib.Path, artifact: CaseArtifact) -> bool:
    """True when the recorded path resolves outside the case it is registered in.

    Registration accepts an outside path and stores it absolute, so such a case
    verifies on the machine that wrote it and nowhere else — and a re-hash reads
    whatever sits at that path now. Verification is where that has to be visible
    (scan F-10).

    A relative path is the same claim in another shape: the join happens here,
    so whether ``../other-case/evidence.bin`` still lands inside the case is a
    question only the resolved path can answer. The check used to return
    ``False`` for every relative path unread, which made a manifest that climbs
    out of the case hash another case's bytes and report them ``verified``
    (scan F-14).
    """
    return not artifact_is_inside_case(case_dir, _resolve_case_artifact_path(case_dir, artifact))


def case_evidence_inventory(
    case_dir: pathlib.Path,
    *,
    artifacts: Sequence[CaseArtifact] | None = None,
    cancel: threading.Event | None = None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    for artifact in list(artifacts or load_case_manifest(case_dir).artifacts):
        if cancel is not None and cancel.is_set():
            # Hashing a large case takes minutes and the dialog that asked for
            # this report may be gone, so the work has to stop between files.
            raise ExportCancelled("case integrity report cancelled")
        artifact_path = _resolve_case_artifact_path(case_dir, artifact)
        exists = artifact_path.exists()
        current_sha256: str | None = None
        current_size_bytes: int | None = None
        status = "missing"

        if exists and artifact_path.is_file():
            if _stored_outside_case(case_dir, artifact):
                # Not hashed: "the bytes at C:/somewhere are unchanged" is a claim
                # about this machine, not about the bundle a recipient receives.
                status = "external"
            else:
                try:
                    current_sha256, current_size_bytes = sha256_file(artifact_path)
                    status = "verified" if artifact.sha256 == current_sha256 else "modified"
                except OSError:
                    status = "unreadable"
        elif exists:
            status = "unsupported"

        rows.append(
            {
                "artifact_id": artifact.artifact_id,
                "path": artifact.path,
                "absolute_path": str(artifact_path.resolve()) if exists else str(artifact_path),
                "category": artifact.category,
                "source_command": artifact.source_command,
                "device_serial": artifact.device_serial,
                "created_at_utc": artifact.created_at_utc,
                "recorded_sha256": artifact.sha256,
                "current_sha256": current_sha256,
                "recorded_size_bytes": artifact.size_bytes,
                "current_size_bytes": current_size_bytes,
                "exists": exists,
                "status": status,
                "input_paths": list(artifact.input_paths),
                "parent_artifact_ids": list(artifact.parent_artifact_ids),
                "metadata": artifact.metadata,
                "description": artifact.description,
            }
        )

    return rows


def _json_key(key: Any) -> str:
    """Return *key* spelled the way ``json.dumps`` writes a mapping key."""
    if isinstance(key, str):
        return key
    if key is True:
        return "true"
    if key is False:
        return "false"
    if key is None:
        return "null"
    return str(key)


def _jsonable(value: Any) -> Any:
    """Return *value* in the shape ``json.loads`` would read it back as.

    The record comparison used to normalise the manifest by dumping it to JSON
    text and parsing it again — three full serialisations of a 5 MB manifest on
    every integrity report (PERF-9). This walks the dataclasses instead, and
    reproduces exactly what that round trip produced: arrays for sequences,
    mappings with string keys, and ``str()`` for a leaf JSON cannot carry, which
    is what the old ``default=str`` did. The comparison is the same or it is a
    bug; the difference is only that nothing is serialised.
    """
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: _jsonable(getattr(value, field.name)) for field in dataclasses.fields(value)
        }
    if isinstance(value, Mapping):
        return {_json_key(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if value is None or isinstance(value, (str, int, float)):
        return value
    return str(value)


def case_record_sync_status(
    case_dir: pathlib.Path, *, manifest: Any | None = None
) -> dict[str, Any]:
    """Compare the derived ``case_manifest.json`` with the case store.

    The SQLite store is the record; ``case_manifest.json`` is a derived copy
    that the GUI browser, the report writers and the bundle exporter read.  The
    snapshot is rewritten after every mutation, so the two agree in normal
    operation — a mismatch means a write was interrupted, or something edited
    the file, and a bundle exported now would carry a record that disagrees
    with the evidence index.

    The comparison reads the file once and normalises the store-side manifest
    in memory; it never serialises the manifest to text (PERF-9).
    """
    manifest = manifest or load_case_manifest(case_dir)
    path = _manifest_path(case_dir)
    expected = _jsonable(manifest)
    if not path.is_file():
        return {
            "in_sync": False,
            "path": str(path),
            "reason": "case_manifest.json is missing",
        }
    try:
        on_disk = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return {
            "in_sync": False,
            "path": str(path),
            "reason": f"case_manifest.json is unreadable: {exc}",
        }
    if on_disk != expected:
        return {
            "in_sync": False,
            "path": str(path),
            "reason": "case_manifest.json does not match the case store",
        }
    return {"in_sync": True, "path": str(path), "reason": None}


def case_integrity_report(
    case_dir: pathlib.Path,
    *,
    artifacts: Sequence[CaseArtifact] | None = None,
    _manifest: Any | None = None,
    _inventory: Sequence[dict[str, Any]] | None = None,
    cancel: threading.Event | None = None,
) -> dict[str, Any]:
    manifest = _manifest or load_case_manifest(case_dir)
    selected_artifacts = list(artifacts or manifest.artifacts)
    # The inventory re-hashes every artifact, so a caller that already has one
    # (report generation) passes it in rather than paying for a second full read.
    inventory = (
        list(_inventory)
        if _inventory is not None
        else case_evidence_inventory(case_dir, artifacts=selected_artifacts, cancel=cancel)
    )
    status_counts = Counter(row["status"] for row in inventory)
    category_counts = Counter(row["category"] for row in inventory)
    custody_chain = build_chain_of_custody_payload(
        case_id=manifest.case_id,
        examiner=manifest.examiner,
        notes=None,
        evidence=case_chain_of_custody_items(
            case_dir, artifacts=selected_artifacts, _inventory=inventory
        ),
    )

    # The verdict is a statement about the evidence, so it follows the inventory,
    # which re-hashes the bytes on disk. Re-verifying the chain built moments ago
    # only proves that log is internally consistent: a tampered artifact used to
    # report ``modified_count=1`` beside ``custody_chain_status=verified``
    # (SCAN_REPORT_Dfs_20261020.md, F-1). The entry-hash verdict is kept, under
    # its own name, because it is still evidence about the generated log.
    entry_chain_status = str((custody_chain.get("verification") or {}).get("status") or "unknown")
    if status_counts.get("modified", 0) or status_counts.get("unreadable", 0):
        custody_status = "invalid"
    elif status_counts.get("missing", 0) or status_counts.get("external", 0):
        custody_status = "unverified"
    else:
        # Nothing registered is not the same answer as everything verified. The
        # word is what a reader scans, and asserting it over an empty inventory is
        # the claim-without-evidence defect this project keeps removing (scan F-9).
        custody_status = "empty" if not inventory else "verified"

    # The store's event log is the case's own audit trail, and the chain is
    # recomputed here. It is read without creating the case or the store:
    # verification must not make the record it checks, or a deleted trail reads as
    # "verified" after the report silently migrates the manifest into a new store
    # (D-1). A corrupt store yields a verdict rather than a traceback (D-2).
    #
    # A broken audit trail is a verdict about the *record*, not about the
    # evidence bytes, so it feeds ``case_record_status`` rather than
    # ``custody_chain_status``: conflating the two would report intact evidence as
    # tampered whenever an event row was lost (evidence-integrity R1/R2).
    try:
        event_records = CaseStore.read_events(case_dir)
    except sqlite3.OperationalError as exc:
        # Locked or not readable right now: the trail may be intact, so this is
        # "cannot verify", not "tampered".
        event_records = []
        event_verification = {"status": "unavailable", "reason": f"store-unreadable: {exc}"}
    except sqlite3.DatabaseError as exc:
        event_records = []
        event_verification = {"status": "invalid", "reason": f"store-unreadable: {exc}"}
    except OSError as exc:
        event_records = []
        event_verification = {"status": "unavailable", "reason": f"store-unreadable: {exc}"}
    else:
        if event_records is None:
            event_records = []
            event_verification = {"status": "unavailable", "reason": "store-missing"}
        else:
            event_verification = verify_event_chain(event_records)

    event_status = event_verification["status"]
    record_status = custody_status
    if event_status == "invalid":
        record_status = "invalid"
    elif event_status == "unavailable" and custody_status in {"verified", "empty"}:
        record_status = "unverified"

    summary: dict[str, Any] = {
        "artifact_count": len(inventory),
        "verified_count": status_counts.get("verified", 0),
        "modified_count": status_counts.get("modified", 0),
        "missing_count": status_counts.get("missing", 0),
        "unreadable_count": status_counts.get("unreadable", 0),
        "external_count": status_counts.get("external", 0),
        "unsupported_count": status_counts.get("unsupported", 0),
        "category_counts": dict(sorted(category_counts.items())),
        "custody_chain_status": custody_status,
        "custody_entry_chain_status": entry_chain_status,
        "case_record_status": record_status,
        "event_chain_status": event_verification["status"],
        "event_chain_event_count": int(event_verification.get("event_count") or 0),
    }
    # The advisory is chosen from the verdict, not from its own recount of the
    # inventory: picking it from ``modified_count``/``missing_count`` alone let an
    # ``invalid`` verdict (an unreadable artifact) sit beside "completed without
    # detected artifact drift" (F-1, advisory half).
    if record_status == "invalid":
        if summary["modified_count"] > 0:
            advisory = "Integrity verification detected modified artifacts; preserve originals and investigate drift before relying on derived conclusions."
        elif summary["unreadable_count"] > 0:
            advisory = (
                f"Integrity verification could not read {summary['unreadable_count']} "
                "artifact(s); the evidence cannot be verified as recorded and derived "
                "conclusions must not be relied on until access is restored."
            )
        elif event_status == "invalid":
            advisory = (
                "The case audit trail does not verify: "
                f"{event_verification.get('reason') or 'the stored event chain is broken'}. "
                "Treat the case record as untrusted until the cause is explained."
            )
        else:
            advisory = (
                "The case audit trail does not verify: the stored event chain "
                f"failed at entry {event_verification.get('event_index')} "
                f"({event_verification.get('reason')}). Treat the case record as "
                "untrusted until the cause is explained."
            )
    elif record_status == "unverified":
        if summary["missing_count"] > 0:
            advisory = "Integrity verification detected missing artifacts; the case workspace is incomplete and downstream reporting should be reviewed carefully."
        elif summary["external_count"] > 0:
            # An external artifact is a statement about this machine, not about the
            # bundle a recipient receives — and saying "audit trail unavailable"
            # here would blame the wrong record (scan F-10).
            advisory = (
                f"{summary['external_count']} artifact(s) are stored outside the case "
                "workspace; they cannot be verified as part of the bundle, and a copy of "
                "the case on another machine will not carry them."
            )
        else:
            advisory = (
                "The case audit trail is unavailable "
                f"({event_verification.get('reason') or 'no event chain could be read'}); "
                "the record of who did what with this evidence cannot be verified."
            )
    elif record_status == "empty":
        advisory = (
            "No artifacts are registered in this case, so there is nothing to verify. "
            "An empty inventory is not a clean verification."
        )
    else:
        advisory = "Integrity verification completed without detected artifact drift across the selected case inventory."

    return {
        "case_dir": str(case_dir),
        "case_id": manifest.case_id,
        "title": manifest.title,
        "examiner": manifest.examiner,
        "verified_at_utc": _utc_now(),
        "summary": summary,
        "case_record_status": record_status,
        "custody_chain": {
            "entry_count": custody_chain.get("entry_count", 0),
            "chain_head_sha256": custody_chain.get("chain_head_sha256"),
            "verification": custody_chain.get("verification") or {},
        },
        "event_chain": event_verification,
        "artifacts": inventory,
        "advisory": advisory,
        "record": case_record_sync_status(case_dir, manifest=manifest),
    }


def case_chain_of_custody_items(
    case_dir: pathlib.Path,
    *,
    artifacts: Sequence[CaseArtifact] | None = None,
    _inventory: Sequence[dict[str, Any]] | None = None,
) -> list[EvidenceItem]:
    """Build the chain-of-custody items for *artifacts*.

    Pass ``_inventory`` when the caller already has one: the inventory re-hashes
    every artifact, and the integrity report used to compute it twice — once for
    the verdict and once here — so an N-artifact case cost 2N reads of the
    evidence for a single report.
    """
    selected_artifacts = list(artifacts or load_case_manifest(case_dir).artifacts)
    inventory = (
        list(_inventory)
        if _inventory is not None
        else case_evidence_inventory(case_dir, artifacts=selected_artifacts)
    )
    inventory_by_id = {row["artifact_id"]: row for row in inventory}

    return [
        EvidenceItem(
            name=f"{artifact.artifact_id} · {pathlib.Path(artifact.path).name}",
            path=str(_resolve_case_artifact_path(case_dir, artifact)),
            sha256=artifact.sha256
            or inventory_by_id.get(artifact.artifact_id, {}).get("current_sha256"),
            category=artifact.category,
            source_command=artifact.source_command,
            device_serial=artifact.device_serial,
            collected_at_utc=artifact.created_at_utc,
            size_bytes=artifact.size_bytes,
            integrity_status=inventory_by_id.get(artifact.artifact_id, {}).get("status"),
            metadata={
                "artifact_id": artifact.artifact_id,
                "parent_artifact_ids": list(artifact.parent_artifact_ids),
                "input_paths": list(artifact.input_paths),
            },
            description=artifact.description,
        )
        for artifact in selected_artifacts
    ]


def case_chain_of_custody_report(
    case_dir: pathlib.Path | None,
    *,
    notes: str | None = None,
    artifacts: Sequence[CaseArtifact] | None = None,
    case_id: str | None = None,
    examiner: str | None = None,
    evidence: Sequence[EvidenceItem] | None = None,
) -> dict[str, Any]:
    """Build the chain-of-custody payload for a case, or for explicit evidence.

    ``case_dir`` may be ``None`` when the caller supplies ``case_id``,
    ``examiner`` and ``evidence`` itself (the ``report chain-of-custody`` CLI can
    run on loose files with no case open). ``evidence`` is also how a caller that
    already built the items passes them in, so the artifacts are not re-read for
    the same report.
    """
    manifest = load_case_manifest(case_dir) if case_dir is not None else None
    resolved_case_id = case_id or (manifest.case_id if manifest is not None else None)
    if not resolved_case_id:
        raise ReportingError("A case id is required to build a chain of custody")
    resolved_examiner = examiner or (manifest.examiner if manifest is not None else "unknown")
    if evidence is not None:
        items = list(evidence)
    elif case_dir is not None:
        items = case_chain_of_custody_items(case_dir, artifacts=artifacts)
    else:
        items = []
    return build_chain_of_custody_payload(
        case_id=resolved_case_id,
        examiner=resolved_examiner,
        notes=notes,
        evidence=items,
    )


def generate_case_chain_of_custody(
    case_dir: pathlib.Path,
    *,
    notes: str | None = None,
    artifacts: Sequence[CaseArtifact] | None = None,
    _manifest: Any | None = None,
    _inventory: Sequence[dict[str, Any]] | None = None,
) -> str:
    """Build the chain-of-custody text for a case.

    Pass ``_inventory`` when the caller already has one: the inventory re-hashes
    every artifact, and the bundle export used to build it twice — once for the
    verdict, once here — so each artifact was read twice per export (PERF-3).
    """
    manifest = _manifest or load_case_manifest(case_dir)
    return generate_chain_of_custody(
        case_id=manifest.case_id,
        examiner=manifest.examiner,
        notes=notes,
        evidence=case_chain_of_custody_items(case_dir, artifacts=artifacts, _inventory=_inventory),
    )


def case_lineage_graph(
    case_dir: pathlib.Path,
    *,
    categories: list[str] | tuple[str, ...] | None = None,
    exclude_categories: list[str] | tuple[str, ...] | None = None,
    source_commands: list[str] | tuple[str, ...] | None = None,
    device_serials: list[str] | tuple[str, ...] | None = None,
    _manifest: Any | None = None,
    _artifacts: Sequence[CaseArtifact] | None = None,
) -> dict[str, Any]:
    manifest = _manifest or load_case_manifest(case_dir)
    artifacts = (
        list(_artifacts)
        if _artifacts is not None
        else _select_case_artifacts(
            manifest,
            categories=categories,
            exclude_categories=exclude_categories,
            source_commands=source_commands,
            device_serials=device_serials,
        )
    )
    artifact_map = {artifact.artifact_id: artifact for artifact in artifacts}
    children_by_parent: dict[str, list[str]] = defaultdict(list)
    edges: list[dict[str, str]] = []

    for artifact in artifacts:
        for parent_id in artifact.parent_artifact_ids:
            if parent_id in artifact_map:
                children_by_parent[parent_id].append(artifact.artifact_id)
                edges.append(
                    {"parent_artifact_id": parent_id, "child_artifact_id": artifact.artifact_id}
                )

    nodes = [
        {
            "artifact_id": artifact.artifact_id,
            "path": artifact.path,
            "category": artifact.category,
            "source_command": artifact.source_command,
            "device_serial": artifact.device_serial,
            "input_paths": artifact.input_paths,
            "parent_artifact_ids": artifact.parent_artifact_ids,
            "child_artifact_ids": children_by_parent.get(artifact.artifact_id, []),
        }
        for artifact in artifacts
    ]

    roots = [
        artifact.artifact_id
        for artifact in artifacts
        if not artifact.parent_artifact_ids
        or all(parent_id not in artifact_map for parent_id in artifact.parent_artifact_ids)
    ]

    return {
        "case_dir": str(case_dir),
        "case_id": manifest.case_id,
        "title": manifest.title,
        "examiner": manifest.examiner,
        "artifact_count": len(artifacts),
        "total_artifact_count": len(manifest.artifacts),
        "filters": _artifact_filter_payload(
            categories=categories,
            exclude_categories=exclude_categories,
            source_commands=source_commands,
            device_serials=device_serials,
        ),
        "root_artifact_ids": roots,
        "nodes": nodes,
        "edges": edges,
    }


def _skipped_link_row(
    case_dir: pathlib.Path, source_path: pathlib.Path, reason: str
) -> dict[str, str]:
    """Name a link the bundle refused, by the path an examiner can inspect."""
    try:
        relative = str(source_path.relative_to(case_dir)).replace("\\", "/")
    except ValueError:
        relative = str(source_path).replace("\\", "/")
    return {"path": relative, "target": str(source_path.resolve()), "reason": reason}


def _add_path_to_zip(
    archive: zipfile.ZipFile,
    *,
    source_path: pathlib.Path,
    bundle_root: str,
    case_dir: pathlib.Path,
    written_arc_names: set[str],
    included_paths: set[str],
    skipped_links: list[dict[str, str]],
) -> None:
    # A link is not evidence: following it ships bytes from outside the case
    # under a case-internal name, which is the same defect the registered
    # artifact check below refuses. Record it and move on.
    if source_path.is_symlink():
        skipped_links.append(_skipped_link_row(case_dir, source_path, "symlink"))
        return
    if not source_path.exists():
        return
    if not artifact_is_inside_case(case_dir, source_path):
        skipped_links.append(_skipped_link_row(case_dir, source_path, "outside-case"))
        return
    if source_path.is_dir():
        for child in sorted(source_path.rglob("*")):
            if child.is_symlink():
                skipped_links.append(_skipped_link_row(case_dir, child, "symlink"))
                continue
            if child.is_file():
                _add_path_to_zip(
                    archive,
                    source_path=child,
                    bundle_root=bundle_root,
                    case_dir=case_dir,
                    written_arc_names=written_arc_names,
                    included_paths=included_paths,
                    skipped_links=skipped_links,
                )
        return

    normalized = _normalize_case_path(case_dir, source_path).replace("\\", "/")
    arcname = f"{bundle_root}/{normalized}"
    if arcname in written_arc_names:
        included_paths.add(normalized)
        return
    archive.write(source_path, arcname=arcname)
    written_arc_names.add(arcname)
    included_paths.add(normalized)


def export_case_bundle(
    *,
    case_dir: pathlib.Path,
    output_path: pathlib.Path,
    include_registered_artifacts: bool = False,
    categories: list[str] | tuple[str, ...] | None = None,
    exclude_categories: list[str] | tuple[str, ...] | None = None,
    source_commands: list[str] | tuple[str, ...] | None = None,
    device_serials: list[str] | tuple[str, ...] | None = None,
    progress: Callable[[int, int], None] | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Zip a case into *output_path*.

    *progress* is called with ``(written, total)`` for the registered artifacts
    selected for the bundle — the count comes from the manifest, not from how far
    the loop got, so a progress line always names the real total.  *cancelled* is
    polled between artifacts; when it returns true the export raises
    :class:`~dfs.core.exceptions.ExportCancelled` and the caller is expected to
    discard the partial archive.  Both default to the old blocking behaviour.
    """
    manifest = load_case_manifest(case_dir)
    bundle_root = manifest.case_id
    selected_artifacts = _select_case_artifacts(
        manifest,
        categories=categories,
        exclude_categories=exclude_categories,
        source_commands=source_commands,
        device_serials=device_serials,
    )
    summary = summarize_case_manifest(
        case_dir,
        categories=categories,
        exclude_categories=exclude_categories,
        source_commands=source_commands,
        device_serials=device_serials,
        _manifest=manifest,
        _artifacts=selected_artifacts,
    )
    graph = case_lineage_graph(
        case_dir,
        categories=categories,
        exclude_categories=exclude_categories,
        source_commands=source_commands,
        device_serials=device_serials,
        _manifest=manifest,
        _artifacts=selected_artifacts,
    )
    integrity = case_integrity_report(case_dir, artifacts=selected_artifacts, _manifest=manifest)
    if not integrity["record"]["in_sync"]:
        raise ReportingError(
            "Refusing to export a case bundle whose record disagrees with the case store: "
            f"{integrity['record']['reason']}. Reopen the case to let the snapshot refresh, "
            "or investigate the workspace before shipping the bundle."
        )
    chain_of_custody = generate_case_chain_of_custody(
        case_dir,
        notes="Generated automatically during case bundle export.",
        artifacts=selected_artifacts,
        _manifest=manifest,
        # The integrity report above already re-hashed the bytes; hand its
        # inventory over instead of making the chain builder read them again.
        _inventory=integrity["artifacts"],
    )
    # The store's event chain is the case's audit trail, and the store itself is
    # not in the zip. Shipping the checked chain keeps the record of who did what
    # with the evidence instead of leaving it on the exporting machine. The
    # verdict comes from the integrity report above, which already verified the
    # chain; only the rows are read here, for the shipped events.json.
    event_verification = integrity["event_chain"]
    # Read without the creating accessor: a missing or corrupt store must not stop
    # the bundle from leaving the machine, and must not be recreated here either.
    try:
        event_records = CaseStore.read_events(case_dir) or []
    except (sqlite3.DatabaseError, OSError):
        event_records = []
    if cancelled is not None and cancelled():
        raise ExportCancelled("bundle export cancelled before it started")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    written_arc_names: set[str] = set()
    included_paths: set[str] = set()
    skipped_links: list[dict[str, str]] = []
    included_artifact_ids: list[str] = []
    missing_registered_artifacts: list[dict[str, str]] = []
    outside_registered_artifacts: list[dict[str, str]] = []

    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for required in (_manifest_path(case_dir), case_dir / "logs", case_dir / "reports"):
            _add_path_to_zip(
                archive,
                source_path=required,
                bundle_root=bundle_root,
                case_dir=case_dir,
                written_arc_names=written_arc_names,
                included_paths=included_paths,
                skipped_links=skipped_links,
            )

        if include_registered_artifacts:
            total_artifacts = len(selected_artifacts)
            if progress is not None:
                progress(0, total_artifacts)
            for written, artifact in enumerate(selected_artifacts, start=1):
                if cancelled is not None and cancelled():
                    raise ExportCancelled(
                        f"bundle export cancelled after {written - 1} of "
                        f"{total_artifacts} artifacts"
                    )
                artifact_path = _resolve_case_artifact_path(case_dir, artifact)
                if not artifact_is_inside_case(case_dir, artifact_path):
                    # The bundle is supposed to be self-contained; an entry that
                    # resolves outside carries someone else's bytes under this
                    # case's name, so it is named rather than shipped (F-14).
                    outside_registered_artifacts.append(
                        {"artifact_id": artifact.artifact_id, "path": artifact.path}
                    )
                    continue
                if artifact_path.resolve() == output_path.resolve() or not artifact_path.exists():
                    missing_registered_artifacts.append(
                        {"artifact_id": artifact.artifact_id, "path": artifact.path}
                    )
                    continue
                _add_path_to_zip(
                    archive,
                    source_path=artifact_path,
                    bundle_root=bundle_root,
                    case_dir=case_dir,
                    written_arc_names=written_arc_names,
                    included_paths=included_paths,
                    skipped_links=skipped_links,
                )
                included_artifact_ids.append(artifact.artifact_id)
                if progress is not None:
                    progress(written, total_artifacts)

        export_payload = {
            "case_dir": str(case_dir),
            "case_id": manifest.case_id,
            "title": manifest.title,
            "examiner": manifest.examiner,
            "workspace_root": manifest.workspace_root,
            "bundle_root": bundle_root,
            "bundle_path": str(output_path.resolve()),
            "exported_at_utc": _utc_now(),
            "include_registered_artifacts": include_registered_artifacts,
            "filters": _artifact_filter_payload(
                categories=categories,
                exclude_categories=exclude_categories,
                source_commands=source_commands,
                device_serials=device_serials,
            ),
            "selected_artifact_count": len(selected_artifacts),
            "total_artifact_count": len(manifest.artifacts),
            "included_paths": sorted(included_paths),
            "skipped_links": skipped_links,
            "included_artifact_ids": sorted(set(included_artifact_ids)),
            "missing_registered_artifacts": missing_registered_artifacts,
            "outside_registered_artifacts": outside_registered_artifacts,
            "summary": summary,
            "graph": graph,
            "integrity_summary": integrity["summary"],
            "chain_of_custody_entry_count": len(selected_artifacts),
            "event_chain_status": event_verification["status"],
            "event_chain_entry_count": len(event_records),
        }
        archive.writestr(
            f"{bundle_root}/bundle/export_metadata.json",
            json.dumps(export_payload, indent=2, sort_keys=True),
        )
        archive.writestr(
            f"{bundle_root}/bundle/case_summary.json", json.dumps(summary, indent=2, sort_keys=True)
        )
        archive.writestr(
            f"{bundle_root}/bundle/case_graph.json", json.dumps(graph, indent=2, sort_keys=True)
        )
        archive.writestr(
            f"{bundle_root}/bundle/integrity_report.json",
            json.dumps(integrity, indent=2, sort_keys=True),
        )
        archive.writestr(f"{bundle_root}/bundle/chain_of_custody.txt", chain_of_custody)
        archive.writestr(
            f"{bundle_root}/bundle/events.json",
            json.dumps(
                {
                    "case_id": manifest.case_id,
                    "verification": event_verification,
                    "events": [dataclasses.asdict(record) for record in event_records],
                },
                indent=2,
                sort_keys=True,
            ),
        )

    return export_payload


def _instant(value: str | None) -> dt.datetime | None:
    """Parse a recorded UTC timestamp, or ``None`` when it is absent or odd.

    Compared as datetimes rather than as strings: ``isoformat`` omits a zero
    microsecond, so a lexicographic minimum would be a property of how the
    clock happened to fall, not of when the event happened.
    """
    if not value:
        return None
    try:
        parsed = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.UTC)
    return parsed.astimezone(dt.UTC)


def _certification_window(
    manifest: Any,
    inventory: Sequence[dict[str, Any]],
    *,
    window_start_utc: str | None,
    window_end_utc: str | None,
) -> dict[str, Any]:
    """Return the UTC interval the certification covers.

    Derived from the record: the earliest instant it knows about (case creation,
    an artifact's collection, a job's start) to the latest (a job's end, an
    artifact's collection, the case's last write). An examiner may state the
    interval instead — a warrant's window is a legal fact, not a property of the
    case store — and the payload records which of the two it is. A window that
    runs backwards is refused: an interval that ends before it starts certifies
    nothing and would be signed anyway.
    """
    starts = [_instant(manifest.created_at_utc)]
    ends = [_instant(manifest.updated_at_utc)]
    for row in inventory:
        collected = _instant(row.get("created_at_utc"))
        starts.append(collected)
        ends.append(collected)
    for job in manifest.jobs:
        starts.append(_instant(job.started_at_utc))
        ends.append(_instant(job.ended_at_utc))

    resolved_start = _instant(window_start_utc) if window_start_utc else None
    resolved_end = _instant(window_end_utc) if window_end_utc else None
    source = "examiner" if (resolved_start or resolved_end) else "case record"
    if resolved_start is None:
        resolved_start = min((value for value in starts if value is not None), default=None)
    if resolved_end is None:
        resolved_end = max((value for value in ends if value is not None), default=None)
    if resolved_start is None or resolved_end is None:
        raise ReportingError(
            "The case record carries no timestamp to certify a UTC window from; "
            "pass --window-start and --window-end"
        )
    if resolved_start > resolved_end:
        raise ReportingError(
            f"The certification window ends before it starts "
            f"({resolved_start.isoformat()} > {resolved_end.isoformat()})"
        )
    return {
        "start_utc": resolved_start.isoformat(),
        "end_utc": resolved_end.isoformat(),
        "timezone": "UTC",
        "source": source,
    }


def case_certification_report(
    case_dir: pathlib.Path,
    *,
    examiner: str | None = None,
    window_start_utc: str | None = None,
    window_end_utc: str | None = None,
    notes: str | None = None,
    _manifest: Any | None = None,
) -> dict[str, Any]:
    """Build the FRE 902(14) certification document for a case.

    One integrity report supplies everything: the per-artifact recorded and
    current SHA-256, the status of each, and the case-level verdicts. Re-hashing
    here a second time would make the document a statement about a different
    read of the same bytes than the one whose verdict it publishes.
    """
    manifest = _manifest or load_case_manifest(case_dir)
    integrity = case_integrity_report(case_dir, _manifest=manifest)
    summary = integrity["summary"]
    inventory = integrity["artifacts"]
    artifacts = [
        {
            "artifact_id": row["artifact_id"],
            "name": pathlib.Path(str(row["path"])).name,
            "path": row["path"],
            "category": row["category"],
            "source_command": row["source_command"],
            "device_serial": row["device_serial"],
            "collected_at_utc": row["created_at_utc"],
            "size_bytes": (
                row["current_size_bytes"]
                if row["current_size_bytes"] is not None
                else row["recorded_size_bytes"]
            ),
            "recorded_sha256": row["recorded_sha256"],
            "current_sha256": row["current_sha256"],
            "status": row["status"],
        }
        for row in inventory
    ]
    status_counts = Counter(row["status"] for row in inventory)
    verdict = {
        "case_record_status": integrity["case_record_status"],
        "custody_chain_status": summary.get("custody_chain_status"),
        "custody_chain_head_sha256": integrity["custody_chain"].get("chain_head_sha256"),
        "audit_trail_status": summary.get("event_chain_status"),
        "artifact_status_counts": dict(sorted(status_counts.items())),
        "advisory": integrity["advisory"],
    }
    return build_certification_payload(
        case={
            "case_id": manifest.case_id,
            "title": manifest.title,
            "created_at_utc": manifest.created_at_utc,
        },
        examiner=examiner or manifest.examiner,
        tool={
            "name": branding.APP_NAME,
            "version": branding.APP_VERSION,
            "engine": branding.ENGINE_NAME,
            "engine_version": branding.ENGINE_VERSION,
        },
        window=_certification_window(
            manifest,
            inventory,
            window_start_utc=window_start_utc,
            window_end_utc=window_end_utc,
        ),
        artifacts=artifacts,
        verdict=verdict,
        generated_at_utc=_utc_now(),
        notes=notes,
    )


def certification_exit_status(payload: Mapping[str, Any]) -> int:
    """Return the exit status for a written certification.

    Same vocabulary as ``report integrity --check``: ``0`` only for a verified
    case record, ``2`` for tampering or an unreadable artifact, ``1`` for any
    other answer that is not a verification. A certification that exits 0 over
    drifted evidence would be the claim-without-evidence defect this product
    exists to remove.
    """
    verdict = str((payload.get("verdict") or {}).get("case_record_status") or "unknown")
    return 0 if verdict == "verified" else 2 if verdict == "invalid" else 1
