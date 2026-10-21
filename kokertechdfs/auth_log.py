"""Persist high-risk authorization records, chained and case-local.

A high-risk action confirmed in the GUI writes an authorization record. When a
case is active the record lives inside that case (``<case>/logs/auth.jsonl``) so
it travels with the bundle a second examiner receives; with no case active it
falls back to the per-user location ``~/Documents/KokertechDFS/auth-log.jsonl``.

Each line is a self-contained JSON object with:

- ``timestamp`` — ISO 8601 UTC timestamp
- ``action_id`` — the action that was authorized
- ``device_serial`` — redacted target device serial (if any)
- ``operator`` — local username
- ``result_summary`` — action result summary (``ok``, ``error``)
- ``prev_hash`` — the previous record's ``entry_hash`` (``""`` for the first)
- ``entry_hash`` — SHA-256 over this record's canonical JSON

The chain makes a deleted, reordered or edited line detectable: the reader
verifies every link and reports the entry where it breaks instead of silently
returning fewer records. Reading is one streaming pass, bounded per line. A
record written before the chain existed is returned and the file is labelled
``legacy``, but every later record that carries a hash is still verified — a
mixed file cannot be used to smuggle an edit past the chain.

The file is append-only. Records are never deleted or modified.

Usage::

    from kokertechdfs.auth_log import append_auth_record, read_auth_records

    append_auth_record(
        action_id="exploit.adb_tcp.connect",
        device_serial="emulator-5554",
        result={"ok": True, "message": "Connected"},
        case_dir=case_path,  # omit for the per-user log
    )

    outcome = read_auth_records(case_dir=case_path)
    if outcome.status == "failed":
        ...
"""

from __future__ import annotations

import getpass
import hashlib
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

#: Name of the auth log written inside an active case.
CASE_LOG_RELATIVE_PATH = Path("logs") / "auth.jsonl"


@dataclass(frozen=True)
class AuthLogRead:
    """The outcome of reading an auth log.

    ``status`` is one of ``ok`` (records present, chain verified), ``empty`` (no
    records), ``legacy`` (records predate the hash chain and could not be
    verified) or ``failed`` (a record is unreadable or the chain is broken).
    ``broken_at`` is the zero-based record index where verification stopped.
    """

    records: list[dict[str, Any]] = field(default_factory=list)
    status: str = "empty"
    error: str | None = None
    broken_at: int | None = None
    path: Path | None = None


def _default_log_path() -> Path:
    """Return the per-user auth log path under Documents/KokertechDFS."""
    return Path.home() / "Documents" / "KokertechDFS" / "auth-log.jsonl"


def _resolve_log_path(
    *, log_path: str | Path | None = None, case_dir: str | Path | None = None
) -> Path:
    """Return the log path for an explicit override, an active case, or the user.

    An explicit ``log_path`` wins so callers (and tests) can pin a file; a case
    keeps its audit trail inside the case; otherwise the per-user path is used.
    """
    if log_path is not None:
        return Path(log_path)
    if case_dir is not None:
        return Path(case_dir) / CASE_LOG_RELATIVE_PATH
    return _default_log_path()


def _canonical_json(record: dict[str, Any]) -> bytes:
    """Return the bytes an entry hash is computed over."""
    return json.dumps(record, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")


def _entry_hash(record: dict[str, Any]) -> str:
    """Return the SHA-256 of *record* excluding its own ``entry_hash`` field."""
    payload = {key: value for key, value in record.items() if key != "entry_hash"}
    return hashlib.sha256(_canonical_json(payload)).hexdigest()


def _last_entry_hash(path: Path) -> str:
    """Return the ``entry_hash`` of the last record in *path*, or ``""``.

    Streams the file so the cost is one pass and memory stays bounded per line;
    a legacy file whose last record has no hash simply restarts the chain.
    """
    last = ""
    try:
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(record, dict):
                    last = str(record.get("entry_hash") or "")
    except OSError:
        return ""
    return last


def append_auth_record(
    action_id: str,
    *,
    device_serial: str | None = None,
    result: dict[str, Any] | None = None,
    operator: str | None = None,
    log_path: str | Path | None = None,
    case_dir: str | Path | None = None,
) -> Path:
    """Append a high-risk authorization record to the audit log.

    Args:
        action_id: The action that was authorized (e.g. ``"exploit.adb_tcp.connect"``).
        device_serial: Target device serial, if any.
        result: Action result summary (``{"ok": ..., "error": ...}``).
        operator: Override for the operator name (defaults to local username).
        log_path: Override for the log file path.
        case_dir: Active case directory; the record is written under
            ``<case_dir>/logs/auth.jsonl`` so it travels with the case.

    Returns:
        The path to the log file that was written.
    """
    path = _resolve_log_path(log_path=log_path, case_dir=case_dir)
    path.parent.mkdir(parents=True, exist_ok=True)

    record: dict[str, Any] = {
        "timestamp": datetime.now(UTC).isoformat(),
        "action_id": action_id,
        "device_serial": _redact_identifier(device_serial),
        "operator": operator or _get_operator(),
        "result_summary": _summarize_result(result),
        "prev_hash": _last_entry_hash(path),
    }
    record["entry_hash"] = _entry_hash(record)

    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, default=str) + "\n")

    return path


def read_auth_records(
    log_path: str | Path | None = None,
    *,
    case_dir: str | Path | None = None,
) -> AuthLogRead:
    """Read the authorization log and verify its hash chain.

    Returns an :class:`AuthLogRead`; an absent file is ``empty``, a verified
    chain is ``ok``, pre-chain records are ``legacy`` (returned, not rejected),
    and an unreadable line or a broken link is ``failed`` with ``broken_at``
    naming the record index and ``error`` saying what did not match.
    """
    path = _resolve_log_path(log_path=log_path, case_dir=case_dir)
    if not path.is_file():
        return AuthLogRead(status="empty", path=path)

    records: list[dict[str, Any]] = []
    expected_prev = ""
    legacy = False
    try:
        with open(path, encoding="utf-8") as handle:
            for index, raw in enumerate(handle):
                line = raw.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as exc:
                    return AuthLogRead(
                        records=records,
                        status="failed",
                        error=f"record {index} is not valid JSON: {exc}",
                        broken_at=index,
                        path=path,
                    )
                if not isinstance(record, dict):
                    return AuthLogRead(
                        records=records,
                        status="failed",
                        error=f"record {index} is not a JSON object",
                        broken_at=index,
                        path=path,
                    )
                stored_hash = record.get("entry_hash")
                stored_prev = record.get("prev_hash")
                if not stored_hash or stored_prev is None:
                    # Records written before the chain existed stay readable;
                    # the file is reported as legacy rather than failing hard.
                    # They do not switch verification off for the records that
                    # follow: a mixed file verifies every hashed record, so one
                    # forged pre-chain line cannot hide a later edit.
                    legacy = True
                    records.append(record)
                    continue
                if stored_prev != expected_prev:
                    return AuthLogRead(
                        records=records,
                        status="failed",
                        error=(
                            f"record {index} does not follow record {index - 1} "
                            "(deleted or reordered entry)"
                        ),
                        broken_at=index,
                        path=path,
                    )
                if _entry_hash(record) != stored_hash:
                    return AuthLogRead(
                        records=records,
                        status="failed",
                        error=f"record {index} was modified after it was written",
                        broken_at=index,
                        path=path,
                    )
                expected_prev = str(stored_hash)
                records.append(record)
    except OSError as exc:
        return AuthLogRead(records=records, status="failed", error=str(exc), path=path)

    if legacy:
        status = "legacy"
    elif records:
        status = "ok"
    else:
        status = "empty"
    return AuthLogRead(records=records, status=status, path=path)


def _redact_identifier(value: str | None) -> str | None:
    """Redact a device identifier while retaining a short correlation suffix."""
    if not value:
        return None
    normalized = str(value)
    if len(normalized) <= 4:
        return "[REDACTED]"
    return f"[REDACTED]…{normalized[-4:]}"


def _get_operator() -> str:
    """Return a stable local operator identifier."""
    try:
        return getpass.getuser() or "unknown"
    except (ImportError, KeyError, OSError):
        return "unknown"


def _summarize_result(result: dict[str, Any] | None) -> dict[str, Any]:
    """Extract a safe summary from an action result for the audit log."""
    if result is None:
        return {"ok": None, "summary": "no result recorded"}
    return {
        "ok": result.get("ok"),
        "message": result.get("message"),
        "error": result.get("error"),
    }
