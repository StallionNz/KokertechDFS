from __future__ import annotations

import datetime as dt
import pathlib
import sqlite3
from typing import Any

from dfs.core._case_models import (  # noqa: F401 — re-exported for case module API
    CaseArtifact,
    CaseJob,
    CaseJobStep,
    CaseManifest,
    CaseRuntimeScript,
    CaseRuntimeSession,
)
from dfs.core._case_store import CaseStore, _manifest_from_json
from dfs.core.logging import get_logger
from dfs.core.path_safety import ensure_child_path, validate_relative_component

_log = get_logger()


def _utc_now() -> str:
    return dt.datetime.now(dt.UTC).isoformat()


#: Case directories whose contents are addressed by a path stored in the case
#: record. A legacy absolute path from another machine is re-rooted here.
_STORED_PATH_ROOTS = ("logs", "derived")


def store_case_path(case_dir: pathlib.Path, path: pathlib.Path) -> str:
    """Return *path* as a case-relative string when it lives inside *path*'s case.

    Job and runtime-session logs used to be stored as absolute paths, which made
    a case record machine-specific: moving the workspace left every log pointer
    pointing at a directory that no longer existed, and a bundle opened
    elsewhere carried the exporter's paths. Relative paths travel with the case.
    """
    try:
        return path.resolve().relative_to(case_dir.resolve()).as_posix()
    except ValueError:
        return str(path)


def resolve_case_stored_path(
    case_dir: pathlib.Path, stored: str, *, label: str = "case path"
) -> pathlib.Path:
    """Resolve a path stored in the case record to an absolute path.

    Relative paths resolve against *case_dir*. Absolute paths are accepted only
    while they still point inside the workspace (older records and the machine
    that wrote them); a stale absolute path is re-rooted on the same
    ``logs/`` or ``derived/`` tail, so a relocated or imported case keeps its
    logs instead of silently reporting none.

    Raises :class:`ValueError` when the stored path cannot be placed inside the
    case workspace: a record must not be able to read or write elsewhere.
    """
    root = case_dir.resolve()
    raw = pathlib.Path(stored)
    if not raw.is_absolute():
        return ensure_child_path(root, root / raw, label=label)

    resolved = raw.resolve()
    if resolved.is_relative_to(root):
        return resolved
    for anchor in _STORED_PATH_ROOTS:
        if anchor not in raw.parts:
            continue
        tail = pathlib.PurePath(*raw.parts[raw.parts.index(anchor) :])
        candidate = (root / pathlib.Path(*tail.parts)).resolve()
        if candidate.is_relative_to(root):
            return candidate
        break
    raise ValueError(f"{label} is outside the case workspace: {stored}")


def _manifest_path(case_dir: pathlib.Path) -> pathlib.Path:
    return case_dir / "case_manifest.json"


def _job_log_path(case_dir: pathlib.Path, job_id: str) -> pathlib.Path:
    path = case_dir / "logs" / "jobs" / f"{job_id}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _runtime_session_log_path(case_dir: pathlib.Path, session_id: str) -> pathlib.Path:
    path = case_dir / "logs" / "runtime" / f"{session_id}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _runtime_session_summary_path(case_dir: pathlib.Path, session_id: str) -> pathlib.Path:
    path = case_dir / "derived" / "runtime" / f"{session_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def case_output_path(case_dir: pathlib.Path, *, area: str, filename: str) -> pathlib.Path:
    safe_area = validate_relative_component(area, label="case output area")
    safe_filename = validate_relative_component(filename, label="case output filename")
    path = case_dir / safe_area / safe_filename
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _normalize_case_path(case_dir: pathlib.Path, path: str | pathlib.Path) -> str:
    raw_path = pathlib.Path(path)
    resolved = raw_path.resolve() if raw_path.is_absolute() else (case_dir / raw_path).resolve()
    try:
        return str(resolved.relative_to(case_dir.resolve()))
    except ValueError:
        return str(resolved)


def create_case_workspace(
    *,
    case_dir: pathlib.Path,
    case_id: str,
    examiner: str,
    title: str,
    notes: str | None = None,
    target_serials: list[str] | None = None,
) -> pathlib.Path:
    case_dir.mkdir(parents=True, exist_ok=True)
    for name in ("evidence", "derived", "reports", "logs", "exports", "tmp"):
        (case_dir / name).mkdir(exist_ok=True)
    (case_dir / "logs" / "jobs").mkdir(parents=True, exist_ok=True)
    (case_dir / "logs" / "runtime").mkdir(parents=True, exist_ok=True)
    (case_dir / "derived" / "runtime").mkdir(parents=True, exist_ok=True)

    now = _utc_now()
    manifest = CaseManifest(
        schema_version=4,
        case_id=case_id,
        title=title,
        examiner=examiner,
        notes=notes,
        created_at_utc=now,
        updated_at_utc=now,
        workspace_root=str(case_dir.resolve()),
        target_serials=list(target_serials or []),
        artifacts=[],
        jobs=[],
        runtime_sessions=[],
    )
    save_case_manifest(case_dir, manifest)
    return case_dir


def load_case_manifest(case_dir: pathlib.Path) -> CaseManifest:
    """Return the case manifest without creating the store it may live in.

    ``case_manifest.json`` is written on every manifest save, so it is the
    portable source of truth; the store is only an index over it. Opening the
    store with ``CaseStore.open`` *creates* it, and migrating a missing store
    from the manifest in the middle of a read made verification manufacture the
    audit trail it was about to verify (D-1). A corrupt store falls back to the
    JSON instead of making the case unopenable (D-2).
    """
    if not CaseStore.store_exists(case_dir):
        return _manifest_from_json(_manifest_path(case_dir))
    try:
        return CaseStore.open(case_dir).load_manifest()
    except sqlite3.DatabaseError:
        _log.warning(
            "case_store_manifest_fallback",
            case_dir=str(case_dir),
            reason="store unreadable; using case_manifest.json",
            exc_info=True,
        )
        return _manifest_from_json(_manifest_path(case_dir))


def save_case_manifest(case_dir: pathlib.Path, manifest: CaseManifest) -> pathlib.Path:
    path = _manifest_path(case_dir)
    CaseStore.open(case_dir).replace_from_manifest(manifest)
    return path


def _next_case_sequence_id(
    case_dir: pathlib.Path, *, kind: str, prefix: str, width: int = 4
) -> str:
    return CaseStore.open(case_dir).allocate_id(kind, prefix=prefix, width=width)


def _json_safe_value(value: Any) -> Any:
    if isinstance(value, pathlib.Path):
        return str(value)
    if isinstance(value, dict):
        return {str(key): _json_safe_value(inner) for key, inner in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe_value(item) for item in value]
    return value
