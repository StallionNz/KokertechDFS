"""Content-provider fallback extraction for unrooted devices.

The SQLite-based extractors require root because they pull provider
databases out of /data/data. Android exposes the same data through its
content providers, which adb can query on any device via
``content query --uri ...``. These helpers run those queries and parse
the output into plain dict rows so the extractors can fall back
transparently when the device is not rooted.

Note: ``content query`` does not support ordering, so rows arrive in
provider-default order (usually newest-first for telephony providers).
"""

from __future__ import annotations

import re
from typing import Any

from dfs.core.device import DeviceManager
from dfs.core.logging import get_logger

log = get_logger()

# Full-column bare queries return every row regardless of any limit we
# could pass (OEM content tool rejects projections), so the join maps
# simply parse up to this many rows.
_MAP_ROW_CAP = 20000


def _parse_row_payload(payload: str) -> dict[str, str | None] | None:
    """Parse one ``Row: N`` payload into a dict, comma-safe.

    ``content query`` separates fields with ``, `` but field values may
    themselves contain commas. Real fields always look like ``key=``,
    so fragments without a ``key=`` prefix are rejoined into the
    previous field.
    """
    # Payload looks like "0 key=value, key=value, ...": drop the row index.
    payload = re.sub(r"^\d+\s+", "", payload, count=1)
    row: dict[str, str | None] = {}
    last_key: str | None = None
    for fragment in payload.split(", "):
        key, sep, value = fragment.partition("=")
        if (
            sep
            and key
            and (last_key is None or key.isidentifier() or key.replace("_", "").isalnum())
        ):
            row[key] = None if value == "NULL" else value
            last_key = key
        elif last_key is not None and row[last_key] is not None:
            # Value contained a comma; reattach this fragment.
            row[last_key] = f"{row[last_key]}, {fragment}"
        # Fragments before any key= are malformed; skip them.
    return row or None


def _run_query(
    devices: DeviceManager, serial: str, uri: str, projection: list[str], timeout_s: float
) -> str | None:
    command = f"content query --uri {uri} --projection {','.join(projection)}"
    try:
        out = devices.shell(serial, command, timeout_s=timeout_s)
        return out or None
    except Exception:
        log.debug("provider_query_failed", exc_info=True, serial=serial, uri=uri)
        return None


def provider_query(
    devices: DeviceManager,
    serial: str,
    uri: str,
    projection: list[str],
    limit: int,
    *,
    timeout_s: float = 60.0,
) -> list[dict[str, str | None]]:
    """Query a content provider via adb and return row dicts.

    Tries the projected query first. Some OEM ``content``
    implementations reject --projection on certain providers, so an
    empty result falls back to a bare query that returns every column
    (the callers select the keys they need from the parsed rows).
    Returns an empty list when the device rejects both forms (missing
    permission, unknown URI, shell error) so callers can fall back or
    raise as appropriate.
    """
    out = _run_query(devices, serial, uri, projection, timeout_s)
    rows = _parse_rows(out, limit)
    if not rows:
        bare = f"content query --uri {uri}"
        try:
            out = devices.shell(serial, bare, timeout_s=timeout_s)
        except Exception:
            log.debug("provider_query_bare_failed", exc_info=True, serial=serial, uri=uri)
            return []
        rows = _parse_rows(out, limit)
    return rows


def _parse_rows(out: str | None, limit: int) -> list[dict[str, str | None]]:
    if not out:
        return []
    rows: list[dict[str, str | None]] = []
    for line in out.splitlines():
        line = line.strip()
        if not line.startswith("Row:"):
            continue
        parsed = _parse_row_payload(line[4:].strip())
        if parsed is not None:
            rows.append(parsed)
        if len(rows) >= limit:
            break
    return rows


def _to_int(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def provider_sms_rows(devices: DeviceManager, serial: str, limit: int) -> list[dict[str, Any]]:
    """SMS messages from content://sms as plain dicts."""
    rows = provider_query(
        devices, serial, "content://sms", ["address", "body", "date", "type"], limit
    )
    return [
        {
            "address": row.get("address"),
            "body": row.get("body"),
            "date_ms": _to_int(row.get("date")),
            "msg_type": _to_int(row.get("type")),
        }
        for row in rows
    ]


def provider_call_log_rows(devices: DeviceManager, serial: str, limit: int) -> list[dict[str, Any]]:
    """Call log entries from content://call_log/calls as plain dicts."""
    rows = provider_query(
        devices,
        serial,
        "content://call_log/calls",
        ["number", "date", "duration", "type", "name"],
        limit,
    )
    return [
        {
            "number": row.get("number"),
            "date_ms": _to_int(row.get("date")),
            "duration_s": _to_int(row.get("duration")),
            "call_type": _to_int(row.get("type")),
            "cached_name": row.get("name"),
        }
        for row in rows
    ]


def provider_contact_rows(devices: DeviceManager, serial: str, limit: int) -> list[dict[str, Any]]:
    """Contacts (name + number where available) as plain dicts.    Numbers come from the contact-data phones URI keyed by
    raw-contact id; names from the contacts URI joined via the raw
    contacts URI (raw id -> contact id). Each source falls back to a
    bare full-column query inside :func:`provider_query` because some
    OEM ``content`` implementations reject --projection.
    """
    phone_rows = provider_query(
        devices,
        serial,
        "content://com.android.contacts/data/phones",
        ["data1", "raw_contact_id"],
        limit * 4,
    )
    contacts: list[dict[str, Any]] = []
    if phone_rows:
        raw_to_contact = _raw_to_contact_ids(devices, serial, limit)
        name_by_id = _contact_names(devices, serial, limit)
        seen: set[tuple[str | None, str | None]] = set()
        for row in phone_rows:
            raw_id = _to_int(row.get("raw_contact_id"))
            cid = raw_to_contact.get(raw_id)
            number = row.get("data1")
            name = name_by_id.get(cid)
            key = (name, number)
            if (number is None and name is None) or key in seen:
                continue
            seen.add(key)
            contacts.append({"display_name": name, "number": number, "contact_id": cid})
            if len(contacts) >= limit:
                break
        if contacts:
            return contacts
    # No numbers exposed: names only.
    rows = provider_query(
        devices,
        serial,
        "content://com.android.contacts/contacts",
        ["display_name", "_id"],
        limit,
    )
    return [
        {
            "display_name": row.get("display_name"),
            "number": None,
            "contact_id": _to_int(row.get("_id")),
        }
        for row in rows
    ]


def _contact_names(devices: DeviceManager, serial: str, limit: int) -> dict[int, str]:
    """Map contact id -> display name from the contacts URI."""
    rows = provider_query(
        devices,
        serial,
        "content://com.android.contacts/contacts",
        ["display_name", "_id"],
        _MAP_ROW_CAP,
    )
    names: dict[int, str] = {}
    for row in rows:
        cid = _to_int(row.get("_id"))
        name = row.get("display_name")
        if cid is not None and name:
            names[cid] = name
    return names


def _raw_to_contact_ids(devices: DeviceManager, serial: str, limit: int) -> dict[int, int]:
    """Map raw-contact id -> contact id from the raw_contacts URI."""
    rows = provider_query(
        devices,
        serial,
        "content://com.android.contacts/raw_contacts",
        ["_id", "contact_id"],
        _MAP_ROW_CAP,
    )
    mapping: dict[int, int] = {}
    for row in rows:
        rid = _to_int(row.get("_id"))
        cid = _to_int(row.get("contact_id"))
        if rid is not None and cid is not None:
            mapping[rid] = cid
    return mapping
