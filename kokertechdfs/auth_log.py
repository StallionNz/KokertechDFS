"""Persist case-neutral high-risk authorization records.

When a high-risk action is confirmed in the GUI without an active case,
the authorization record is written to a session log file so it survives
beyond the application session.  This provides an audit trail even when
no case workspace exists to hold the record.

Records are stored as JSON Lines (``.jsonl``) in:

    ``~/Documents/KokertechDFS/auth-log.jsonl``

Each line is a self-contained JSON object with:

- ``timestamp`` — ISO 8601 UTC timestamp
- ``action_id`` — the action that was authorized
- ``device_serial`` — target device serial (if any)
- ``operator`` — local username
- ``result`` — action result summary (``ok``, ``error``)

The file is append-only.  Records are never deleted or modified.
The log can be exported as part of a formal report or reviewed
in a text editor.

Usage::

    from kokertechdfs.auth_log import append_auth_record

    append_auth_record(
        action_id="exploit.adb_tcp.connect",
        device_serial="emulator-5554",
        result={"ok": True, "message": "Connected"},
    )
"""

from __future__ import annotations

import getpass
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def _default_log_path() -> Path:
    """Return the default auth log path under Documents/KokertechDFS."""
    return Path.home() / "Documents" / "KokertechDFS" / "auth-log.jsonl"


def append_auth_record(
    action_id: str,
    *,
    device_serial: str | None = None,
    result: dict[str, Any] | None = None,
    operator: str | None = None,
    log_path: str | Path | None = None,
) -> Path:
    """Append a high-risk authorization record to the audit log.

    Args:
        action_id: The action that was authorized (e.g. ``"exploit.adb_tcp.connect"``).
        device_serial: Target device serial, if any.
        result: Action result summary (``{"ok": ..., "error": ...}``).
        operator: Override for the operator name (defaults to local username).
        log_path: Override for the log file path.

    Returns:
        The path to the log file that was written.
    """
    path = Path(log_path) if log_path is not None else _default_log_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    record = {
        "timestamp": datetime.now(UTC).isoformat(),
        "action_id": action_id,
        "device_serial": _redact_identifier(device_serial),
        "operator": operator or _get_operator(),
        "result_summary": _summarize_result(result),
    }

    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, default=str) + "\n")

    return path


def read_auth_records(
    log_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Read all authorization records from the log file.

    Returns an empty list if the file doesn't exist or is empty.
    """
    path = Path(log_path) if log_path is not None else _default_log_path()
    if not path.is_file():
        return []

    records: list[dict[str, Any]] = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    records.append(json.loads(line))
    except (json.JSONDecodeError, OSError):
        pass
    return records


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
