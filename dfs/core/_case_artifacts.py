from __future__ import annotations

import dataclasses
import json
import pathlib
from collections.abc import Iterable, Mapping
from typing import Any

from dfs.core._case_common import (
    _normalize_case_path,
    _utc_now,
    load_case_manifest,
)
from dfs.core._case_models import CaseArtifact, CaseArtifactRegistration, CaseManifest
from dfs.core._case_store import CaseStore
from dfs.core.exceptions import ArtifactOutsideCaseError
from dfs.core.hashing import sha256_file


def artifact_is_inside_case(case_dir: pathlib.Path, path: str | pathlib.Path) -> bool:
    """Return whether *path* resolves inside *case_dir*.

    The one test both registration and the report writers use before treating a
    file as part of the case bundle.
    """
    try:
        pathlib.Path(path).resolve().relative_to(pathlib.Path(case_dir).resolve())
    except (OSError, TypeError, ValueError):
        return False
    return True


def _artifact_ids_for_paths(
    manifest: CaseManifest, *, case_dir: pathlib.Path, paths: list[str]
) -> list[str]:
    wanted = {_normalize_case_path(case_dir, p) for p in paths}
    return [artifact.artifact_id for artifact in manifest.artifacts if artifact.path in wanted]


def find_case_artifact(case_dir: pathlib.Path, *, path: str | pathlib.Path) -> CaseArtifact | None:
    manifest = load_case_manifest(case_dir)
    wanted = _normalize_case_path(case_dir, path)
    return next(
        (artifact for artifact in reversed(manifest.artifacts) if artifact.path == wanted), None
    )


def find_case_artifact_by_id(case_dir: pathlib.Path, *, artifact_id: str) -> CaseArtifact | None:
    manifest = load_case_manifest(case_dir)
    return next(
        (artifact for artifact in manifest.artifacts if artifact.artifact_id == artifact_id), None
    )


def _sorted_filter_values(values: list[str] | tuple[str, ...] | None) -> list[str]:
    return sorted({value for value in values or [] if value})


def _artifact_filter_payload(
    *,
    categories: list[str] | tuple[str, ...] | None = None,
    exclude_categories: list[str] | tuple[str, ...] | None = None,
    source_commands: list[str] | tuple[str, ...] | None = None,
    device_serials: list[str] | tuple[str, ...] | None = None,
) -> dict[str, list[str]]:
    return {
        "categories": _sorted_filter_values(categories),
        "exclude_categories": _sorted_filter_values(exclude_categories),
        "source_commands": _sorted_filter_values(source_commands),
        "device_serials": _sorted_filter_values(device_serials),
    }


def _select_case_artifacts(
    manifest: CaseManifest,
    *,
    categories: list[str] | tuple[str, ...] | None = None,
    exclude_categories: list[str] | tuple[str, ...] | None = None,
    source_commands: list[str] | tuple[str, ...] | None = None,
    device_serials: list[str] | tuple[str, ...] | None = None,
) -> list[CaseArtifact]:
    filters = _artifact_filter_payload(
        categories=categories,
        exclude_categories=exclude_categories,
        source_commands=source_commands,
        device_serials=device_serials,
    )

    def _matches(artifact: CaseArtifact) -> bool:
        if filters["categories"] and artifact.category not in filters["categories"]:
            return False
        if filters["exclude_categories"] and artifact.category in filters["exclude_categories"]:
            return False
        if filters["source_commands"] and artifact.source_command not in filters["source_commands"]:
            return False
        device_name = artifact.device_serial or "unknown"
        if filters["device_serials"] and device_name not in filters["device_serials"]:
            return False
        return True

    return [artifact for artifact in manifest.artifacts if _matches(artifact)]


def _latest_artifact_index_for_path(manifest: CaseManifest, *, stored_path: str) -> int | None:
    for idx in range(len(manifest.artifacts) - 1, -1, -1):
        if manifest.artifacts[idx].path == stored_path:
            return idx
    return None


def _artifact_registration_identity_matches(
    artifact: CaseArtifact,
    *,
    category: str,
    source_command: str,
    device_serial: str | None,
) -> bool:
    return (
        artifact.category == category
        and artifact.source_command == source_command
        and artifact.device_serial == device_serial
    )


def _artifact_registration_payload_matches(
    artifact: CaseArtifact,
    *,
    category: str,
    source_command: str,
    sha256: str,
    size_bytes: int,
    device_serial: str | None,
    input_paths: list[str],
    parent_artifact_ids: list[str],
    metadata: dict[str, Any],
    description: str | None,
) -> bool:
    return (
        artifact.category == category
        and artifact.source_command == source_command
        and artifact.sha256 == sha256
        and artifact.size_bytes == size_bytes
        and artifact.device_serial == device_serial
        and artifact.input_paths == input_paths
        and artifact.parent_artifact_ids == parent_artifact_ids
        and artifact.metadata == metadata
        and artifact.description == description
    )


def _artifact_matches_text(
    artifact: CaseArtifact,
    *,
    query: str | None = None,
    path_contains: str | None = None,
    metadata_contains: str | None = None,
) -> bool:
    if query:
        needle = query.lower()
        haystacks = [
            artifact.artifact_id,
            artifact.path,
            artifact.category,
            artifact.source_command,
            artifact.device_serial or "unknown",
            json.dumps(artifact.metadata, sort_keys=True),
        ]
        if not any(needle in value.lower() for value in haystacks):
            return False
    if path_contains and path_contains.lower() not in artifact.path.lower():
        return False
    if (
        metadata_contains
        and metadata_contains.lower() not in json.dumps(artifact.metadata, sort_keys=True).lower()
    ):
        return False
    return True


def _artifact_summary_payload(artifact: CaseArtifact) -> dict[str, Any]:
    return {
        "artifact_id": artifact.artifact_id,
        "path": artifact.path,
        "category": artifact.category,
        "source_command": artifact.source_command,
        "device_serial": artifact.device_serial,
        "size_bytes": artifact.size_bytes,
        "created_at_utc": artifact.created_at_utc,
        "parent_artifact_ids": artifact.parent_artifact_ids,
        "input_paths": artifact.input_paths,
        "description": artifact.description,
    }


def query_case_artifacts(
    case_dir: pathlib.Path,
    *,
    categories: list[str] | tuple[str, ...] | None = None,
    exclude_categories: list[str] | tuple[str, ...] | None = None,
    source_commands: list[str] | tuple[str, ...] | None = None,
    device_serials: list[str] | tuple[str, ...] | None = None,
    query: str | None = None,
    path_contains: str | None = None,
    metadata_contains: str | None = None,
    limit: int | None = None,
) -> dict[str, Any]:
    manifest = load_case_manifest(case_dir)
    artifacts = _select_case_artifacts(
        manifest,
        categories=categories,
        exclude_categories=exclude_categories,
        source_commands=source_commands,
        device_serials=device_serials,
    )
    matched = [
        artifact
        for artifact in artifacts
        if _artifact_matches_text(
            artifact, query=query, path_contains=path_contains, metadata_contains=metadata_contains
        )
    ]
    if limit is not None:
        matched = matched[:limit]
    return {
        "case_dir": str(case_dir),
        "case_id": manifest.case_id,
        "title": manifest.title,
        "examiner": manifest.examiner,
        "artifact_count": len(matched),
        "total_artifact_count": len(manifest.artifacts),
        "filters": _artifact_filter_payload(
            categories=categories,
            exclude_categories=exclude_categories,
            source_commands=source_commands,
            device_serials=device_serials,
        ),
        "search": {
            "query": query,
            "path_contains": path_contains,
            "metadata_contains": metadata_contains,
            "limit": limit,
        },
        "artifacts": [_artifact_summary_payload(artifact) for artifact in matched],
    }


def case_artifact_details(
    case_dir: pathlib.Path,
    *,
    artifact_id: str | None = None,
    path: str | pathlib.Path | None = None,
) -> dict[str, Any] | None:
    manifest = load_case_manifest(case_dir)
    artifact: CaseArtifact | None = None
    if artifact_id is not None:
        artifact = next(
            (item for item in manifest.artifacts if item.artifact_id == artifact_id), None
        )
    elif path is not None:
        wanted = _normalize_case_path(case_dir, path)
        artifact = next(
            (item for item in reversed(manifest.artifacts) if item.path == wanted), None
        )
    if artifact is None:
        return None

    child_artifacts = [
        item for item in manifest.artifacts if artifact.artifact_id in item.parent_artifact_ids
    ]
    parent_map = {item.artifact_id: item for item in manifest.artifacts}
    parent_artifacts = [
        parent_map[parent_id]
        for parent_id in artifact.parent_artifact_ids
        if parent_id in parent_map
    ]
    missing_parent_ids = [
        parent_id for parent_id in artifact.parent_artifact_ids if parent_id not in parent_map
    ]

    return {
        "case_dir": str(case_dir),
        "case_id": manifest.case_id,
        "title": manifest.title,
        "examiner": manifest.examiner,
        "artifact": dataclasses.asdict(artifact),
        "parents": [_artifact_summary_payload(item) for item in parent_artifacts],
        "children": [_artifact_summary_payload(item) for item in child_artifacts],
        "missing_parent_ids": missing_parent_ids,
    }


def case_artifact_lineage(
    case_dir: pathlib.Path,
    *,
    artifact_id: str | None = None,
    path: str | pathlib.Path | None = None,
) -> dict[str, Any] | None:
    payload = case_artifact_details(case_dir, artifact_id=artifact_id, path=path)
    if payload is None:
        return None
    artifact = payload["artifact"]
    return {
        "case_dir": str(case_dir),
        "case_id": payload["case_id"],
        "title": payload["title"],
        "examiner": payload["examiner"],
        "artifact": _artifact_summary_payload(CaseArtifact(**artifact)),
        "parents": payload["parents"],
        "children": payload["children"],
        "missing_parent_ids": payload["missing_parent_ids"],
    }


def register_case_artifact(
    *,
    case_dir: pathlib.Path,
    path: pathlib.Path,
    category: str,
    source_command: str,
    device_serial: str | None = None,
    input_paths: list[str] | None = None,
    parent_artifact_ids: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
    description: str | None = None,
    on_conflict: str = "auto",
) -> CaseArtifact:
    return register_case_artifact_with_status(
        case_dir=case_dir,
        path=path,
        category=category,
        source_command=source_command,
        device_serial=device_serial,
        input_paths=input_paths,
        parent_artifact_ids=parent_artifact_ids,
        metadata=metadata,
        description=description,
        on_conflict=on_conflict,
    ).artifact


def register_case_artifacts(
    *, case_dir: pathlib.Path, specs: Iterable[Mapping[str, Any]]
) -> list[CaseArtifactRegistration]:
    """Register several artifacts with one manifest load and one snapshot write.

    ``extract all`` registers its outputs in a loop, and each registration used
    to read the whole manifest for its conflict check and write
    ``case_manifest.json`` again — 200 outputs cost 200 full reads and 200
    whole-file writes of a case that already holds thousands of artifacts. Here
    the manifest is carried from one registration to the next and the snapshot
    is written once, after the last one, by :meth:`CaseStore.deferred_snapshot`.

    Each spec is a keyword mapping for :func:`register_case_artifact_with_status`
    (``path``, ``category``, ``source_command`` and their options). A registration
    that raises leaves the batch half-done in the store and writes no snapshot,
    which is the same outcome the caller would get from the loop it replaces.
    """
    store = CaseStore.open(case_dir)
    manifest = store.load_manifest()
    registrations: list[CaseArtifactRegistration] = []
    with store.deferred_snapshot():
        for spec in specs:
            registration, manifest = _register_case_artifact_in(
                store=store, manifest=manifest, case_dir=case_dir, **dict(spec)
            )
            registrations.append(registration)
    return registrations


def register_case_artifact_with_status(
    *,
    case_dir: pathlib.Path,
    path: pathlib.Path,
    category: str,
    source_command: str,
    device_serial: str | None = None,
    input_paths: list[str] | None = None,
    parent_artifact_ids: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
    description: str | None = None,
    on_conflict: str = "auto",
) -> CaseArtifactRegistration:
    # One store instance for the whole registration: the conflict check, the id
    # allocation and the persist all used to open their own, and each open
    # re-created the schema (see CaseStore._schema_is_current).
    store = CaseStore.open(case_dir)
    registration, _manifest = _register_case_artifact_in(
        store=store,
        manifest=store.load_manifest(),
        case_dir=case_dir,
        path=path,
        category=category,
        source_command=source_command,
        device_serial=device_serial,
        input_paths=input_paths,
        parent_artifact_ids=parent_artifact_ids,
        metadata=metadata,
        description=description,
        on_conflict=on_conflict,
    )
    return registration


def _register_case_artifact_in(
    *,
    store: CaseStore,
    manifest: CaseManifest,
    case_dir: pathlib.Path,
    path: pathlib.Path,
    category: str,
    source_command: str,
    device_serial: str | None = None,
    input_paths: list[str] | None = None,
    parent_artifact_ids: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
    description: str | None = None,
    on_conflict: str = "auto",
) -> tuple[CaseArtifactRegistration, CaseManifest]:
    """Register one artifact against *manifest* and return the manifest after it."""
    if on_conflict not in {"auto", "replace", "duplicate", "error"}:
        raise ValueError(f"Unsupported on_conflict mode: {on_conflict}")

    resolved = path.resolve()
    case_root = case_dir.resolve()
    try:
        stored_path = str(resolved.relative_to(case_root))
    except ValueError as exc:
        # A stored absolute path verifies only on the machine that registered it:
        # the recipient has no such disk, and a re-hash reads whatever sits there
        # now. Refuse by name, before the bytes are hashed or anything is written
        # (scan F-10).
        raise ArtifactOutsideCaseError(
            f"Artifact path {resolved} is outside the case root {case_root}: a case "
            "bundle must carry the bytes its manifest claims. Copy the file into the "
            "case and register it there."
        ) from exc
    sha256, size_bytes = sha256_file(resolved)
    created_at = _utc_now()
    normalized_input_paths = [_normalize_case_path(case_dir, p) for p in list(input_paths or [])]
    resolved_parent_ids = list(parent_artifact_ids or [])
    for artifact_id in _artifact_ids_for_paths(
        manifest, case_dir=case_dir, paths=normalized_input_paths
    ):
        if artifact_id not in resolved_parent_ids:
            resolved_parent_ids.append(artifact_id)
    resolved_metadata = dict(metadata or {})
    resolved_description = description or _default_artifact_description(category, source_command)
    existing_idx = _latest_artifact_index_for_path(manifest, stored_path=stored_path)
    existing_artifact = manifest.artifacts[existing_idx] if existing_idx is not None else None

    if existing_artifact is not None:
        if on_conflict == "error":
            raise ValueError(
                f"Artifact path already registered: {stored_path} ({existing_artifact.artifact_id})"
            )

        if on_conflict == "auto" and not _artifact_registration_identity_matches(
            existing_artifact,
            category=category,
            source_command=source_command,
            device_serial=device_serial,
        ):
            raise ValueError(
                "Artifact path collision for "
                f"{stored_path}: existing={existing_artifact.artifact_id} "
                f"[{existing_artifact.category} via {existing_artifact.source_command}] "
                "Use on_conflict='replace' or 'duplicate' to override."
            )

        if on_conflict in {"auto", "replace"}:
            if existing_idx is None:
                raise RuntimeError("artifact conflict index missing")
            if _artifact_registration_payload_matches(
                existing_artifact,
                category=category,
                source_command=source_command,
                sha256=sha256,
                size_bytes=size_bytes,
                device_serial=device_serial,
                input_paths=normalized_input_paths,
                parent_artifact_ids=resolved_parent_ids,
                metadata=resolved_metadata,
                description=resolved_description,
            ):
                return (
                    CaseArtifactRegistration(artifact=existing_artifact, action="reused"),
                    manifest,
                )

            updated_artifact = dataclasses.replace(
                existing_artifact,
                category=category,
                source_command=source_command,
                sha256=sha256,
                size_bytes=size_bytes,
                created_at_utc=created_at,
                device_serial=device_serial,
                input_paths=normalized_input_paths,
                parent_artifact_ids=resolved_parent_ids,
                metadata=resolved_metadata,
                description=resolved_description,
            )
            updated_manifest = dataclasses.replace(
                manifest,
                updated_at_utc=created_at,
                artifacts=[
                    *manifest.artifacts[:existing_idx],
                    updated_artifact,
                    *manifest.artifacts[existing_idx + 1 :],
                ],
            )
            store.persist_artifact(
                updated_artifact,
                case_updated_at_utc=created_at,
                event_type="artifact.updated",
                snapshot=updated_manifest,
            )
            return (
                CaseArtifactRegistration(artifact=updated_artifact, action="updated"),
                updated_manifest,
            )

    artifact = CaseArtifact(
        artifact_id=store.allocate_id("artifact", prefix="artifact"),
        path=stored_path,
        category=category,
        source_command=source_command,
        sha256=sha256,
        size_bytes=size_bytes,
        created_at_utc=created_at,
        device_serial=device_serial,
        input_paths=normalized_input_paths,
        parent_artifact_ids=resolved_parent_ids,
        metadata=resolved_metadata,
        description=resolved_description,
    )
    created_manifest = dataclasses.replace(
        manifest, updated_at_utc=created_at, artifacts=[*manifest.artifacts, artifact]
    )
    store.persist_artifact(
        artifact,
        case_updated_at_utc=created_at,
        event_type="artifact.created",
        snapshot=created_manifest,
    )
    return CaseArtifactRegistration(artifact=artifact, action="created"), created_manifest


# Category prefix -> human-readable summary used when a caller registers an
# artifact without an explicit description. Exact-category entries win over
# prefix entries; unknown categories fall back to a source-command summary so
# every registered artifact still carries a readable description.
_DEFAULT_DESCRIPTION_BY_PREFIX: dict[str, str] = {
    "report-": "Report output generated by the reporting pipeline.",
    "chain-of-custody": "Chain-of-custody log linking each evidence file to its recorded hash.",
    "case-enrichment": "Derived case-enrichment dataset (IOC/CVE/anomaly runs over selected artifacts).",
    "forensics-snapshot": "Device filesystem snapshot archive.",
    "forensics-snapshot-meta": "Metadata sidecar for the device snapshot.",
    "forensics-snapshot-key": "Encryption key sidecar for the device snapshot.",
    "forensics-": "Forensic analysis output derived from evidence.",
    "network-capture": "Raw PCAP network capture from the device.",
    "network-": "Network analysis output derived from captured traffic.",
    "intel-": "Threat-intelligence lookup result (IOC/CVE/VT/OTX/STIX/TAXII).",
    "apk-": "APK analysis output (manifest, permissions, risk, or decompile).",
    "ai-": "AI analysis output (anomaly scores, classification, or predictions).",
    "security-": "Security assessment output (posture, malware, or hardening signals).",
    "crypto-": "Crypto wallet analysis output.",
    "runtime-script": "Saved Frida instrumentation script snapshot.",
    "runtime-session-log": "JSONL event stream for the runtime session.",
    "runtime-session": "Runtime session summary and event log.",
    "runtime-": "Runtime instrumentation output.",
    "extract-": "Extracted device evidence dataset.",
    "extract-all-output": "Extracted device evidence dataset.",
    "crack-": "Credential recovery output.",
    "custody-log": "Device pull custody log entry.",
    "analyze-evidence": "Composite evidence analysis output.",
    "evasion": "Evasion test output.",
    "crypto": "Crypto wallet analysis output.",
    "network": "Network analysis output.",
}


def _default_artifact_description(category: str, source_command: str) -> str:
    """Return a human-readable description for a registered artifact."""
    if category in _DEFAULT_DESCRIPTION_BY_PREFIX:
        return _DEFAULT_DESCRIPTION_BY_PREFIX[category]
    for prefix, description in _DEFAULT_DESCRIPTION_BY_PREFIX.items():
        if category.startswith(prefix):
            return description
    return f"Output produced by {source_command or 'case action'}."
