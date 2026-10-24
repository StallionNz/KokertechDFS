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

import dataclasses
import re
from typing import Any

from dfs.core.device import DeviceManager
from dfs.core.exceptions import DeviceError
from dfs.core.logging import get_logger

log = get_logger()

# Full-column bare queries return every row regardless of any limit we
# could pass (OEM content tool rejects projections), so the join maps
# simply parse up to this many rows.
_MAP_ROW_CAP = 20000


@dataclasses.dataclass(frozen=True)
class ProviderQuery:
    """Outcome of one content-provider read.

    ``failed`` answers "could the query be run at all". An empty ``rows`` with
    ``failed=False`` means the provider answered and held nothing — which is a
    real empty inbox, not an unreadable one.
    """

    rows: list[dict[str, str | None]]
    failed: bool = False
    error: str | None = None


class ProviderReadError(DeviceError):
    """The provider could not be queried, so its emptiness is unproven."""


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


def _shell(
    devices: DeviceManager, serial: str, command: str, timeout_s: float, *, event: str
) -> tuple[str | None, str | None]:
    """Run one shell command, returning ``(output, error)``.

    ``error`` is ``None`` exactly when the command ran; the output may still be
    empty then, and the caller must treat that as an answer rather than a
    failure.
    """
    try:
        out = devices.shell(serial, command, timeout_s=timeout_s)
    except Exception as exc:  # noqa: BLE001 — any shell failure is a read failure
        log.debug(event, exc_info=True, serial=serial, error=str(exc))
        return None, str(exc) or type(exc).__name__
    return out or None, None


def provider_query_result(
    devices: DeviceManager,
    serial: str,
    uri: str,
    projection: list[str],
    limit: int,
    *,
    timeout_s: float = 60.0,
) -> ProviderQuery:
    """Query a content provider and say whether the query itself ran.

    Tries the projected query first, then a bare full-column query for the OEM
    ``content`` builds that reject ``--projection``. A projected query that ran
    and returned nothing is an answer: the bare retry is attempted for OEM
    compatibility, but if that retry fails the empty answer still stands.
    """
    command = f"content query --uri {uri} --projection {','.join(projection)}"
    out, error = _shell(devices, serial, command, timeout_s, event="provider_query_failed")
    if error is None:
        rows = _parse_rows(out, limit)
        if rows:
            return ProviderQuery(rows=rows)
        bare_out, _bare_error = _shell(
            devices,
            serial,
            f"content query --uri {uri}",
            timeout_s,
            event="provider_query_bare_failed",
        )
        return ProviderQuery(rows=_parse_rows(bare_out, limit))

    bare_out, bare_error = _shell(
        devices,
        serial,
        f"content query --uri {uri}",
        timeout_s,
        event="provider_query_bare_failed",
    )
    if bare_error is None:
        return ProviderQuery(rows=_parse_rows(bare_out, limit))
    return ProviderQuery(rows=[], failed=True, error=bare_error or error)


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

    Returns an empty list for both outcomes; callers that must tell an empty
    provider from an unreadable one use :func:`provider_query_result`.
    """
    return provider_query_result(devices, serial, uri, projection, limit, timeout_s=timeout_s).rows


def _rows_or_raise(result: ProviderQuery, what: str) -> list[dict[str, str | None]]:
    """Return the rows, or raise when the query never ran."""
    if result.failed:
        detail = f": {result.error}" if result.error else ""
        raise ProviderReadError(f"Unable to read {what} from the content provider{detail}")
    return result.rows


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
    rows = _rows_or_raise(
        provider_query_result(
            devices, serial, "content://sms", ["address", "body", "date", "type"], limit
        ),
        "SMS messages",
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
    rows = _rows_or_raise(
        provider_query_result(
            devices,
            serial,
            "content://call_log/calls",
            ["number", "date", "duration", "type", "name"],
            limit,
        ),
        "call log entries",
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
    phone_rows = _rows_or_raise(
        provider_query_result(
            devices,
            serial,
            "content://com.android.contacts/data/phones",
            ["data1", "raw_contact_id"],
            limit * 4,
        ),
        "contact phone numbers",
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
    rows = _rows_or_raise(
        provider_query_result(
            devices,
            serial,
            "content://com.android.contacts/contacts",
            ["display_name", "_id"],
            limit,
        ),
        "contacts",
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
    rows = _rows_or_raise(
        provider_query_result(
            devices,
            serial,
            "content://com.android.contacts/contacts",
            ["display_name", "_id"],
            _MAP_ROW_CAP,
        ),
        "contact names",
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
    rows = _rows_or_raise(
        provider_query_result(
            devices,
            serial,
            "content://com.android.contacts/raw_contacts",
            ["_id", "contact_id"],
            _MAP_ROW_CAP,
        ),
        "raw contacts",
    )
    mapping: dict[int, int] = {}
    for row in rows:
        rid = _to_int(row.get("_id"))
        cid = _to_int(row.get("contact_id"))
        if rid is not None and cid is not None:
            mapping[rid] = cid
    return mapping
