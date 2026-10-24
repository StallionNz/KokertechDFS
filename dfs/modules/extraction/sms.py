from __future__ import annotations

import dataclasses
import pathlib
import sqlite3

from dfs.core.device import DeviceManager
from dfs.core.exceptions import DeviceError
from dfs.core.logging import get_logger
from dfs.core.security import secure_temp_dir
from dfs.core.sqlite_io import open_evidence_db
from dfs.modules.extraction._provider_query import provider_sms_rows

log = get_logger()


@dataclasses.dataclass(frozen=True)
class SmsMessage:
    """Single SMS row from the device SMS database."""

    address: str | None
    body: str | None
    date_ms: int | None
    msg_type: int | None
    #: Columns the database does not expose. A missing column is not a stored
    #: NULL: the ladder below fills unreadable columns with NULL, and this field
    #: is what lets a reader tell the two apart.
    missing_columns: tuple[str, ...] = ()


_SMS_COLUMNS = ("address", "body", "date", "type")

#: Column ladders for schema drift, most complete first. The selected names are
#: recorded so an unreadable column is reported rather than rendered as NULL.
_SMS_QUERIES: tuple[tuple[tuple[str, ...], str], ...] = (
    (
        ("address", "body", "date", "type"),
        "SELECT address, body, date, type FROM sms ORDER BY date DESC LIMIT ?",
    ),
    (
        ("address", "body", "date"),
        "SELECT address, body, date, NULL as type FROM sms ORDER BY date DESC LIMIT ?",
    ),
    (
        ("address", "body"),
        "SELECT address, body, NULL as date, NULL as type FROM sms LIMIT ?",
    ),
)


def _parse_mmssms_db(db_path: pathlib.Path, limit: int) -> list[SmsMessage]:
    con = open_evidence_db(db_path)
    try:
        cur = None
        selected: tuple[str, ...] = ()
        for columns, query in _SMS_QUERIES:
            try:
                cur = con.execute(query, (limit,))
                selected = columns
                break
            except sqlite3.Error:
                cur = None
        if cur is None:
            return []
        missing = tuple(name for name in _SMS_COLUMNS if name not in selected)
        if missing:
            log.warning(
                "sms_columns_unavailable",
                columns=list(missing),
                database=str(db_path),
            )
        out: list[SmsMessage] = []
        for address, body, date, msg_type in cur.fetchall():
            out.append(
                SmsMessage(
                    address=address,
                    body=body,
                    date_ms=int(date) if date is not None else None,
                    msg_type=int(msg_type) if msg_type is not None else None,
                    missing_columns=missing,
                )
            )
        return out
    finally:
        con.close()


def extract_sms(devices: DeviceManager, serial: str, limit: int = 200) -> list[SmsMessage]:
    """Extract recent SMS messages from a rooted Android device.

    Args:
        devices: Device manager.
        serial: Device serial.
        limit: Max number of messages.

    Returns:
        Parsed SMS messages, newest-first when available.

    Raises:
        DeviceError: If the database cannot be read, or the content-provider query
            itself fails on an unrooted device (``ProviderReadError``). An empty
            provider answer is an empty inbox and is not an error.
        ValueError: If limit is invalid.
    """
    if limit <= 0:
        raise ValueError("limit must be > 0")
    if not devices.has_root(serial):
        # Unrooted fallback: query the SMS content provider over adb. A failed
        # query raises from ``provider_sms_rows``; an empty answer is returned as
        # an empty list, because "no messages" and "no root" are different facts.
        rows = provider_sms_rows(devices, serial, limit)
        return [
            SmsMessage(
                address=row["address"],
                body=row["body"],
                date_ms=row["date_ms"],
                msg_type=row["msg_type"],
            )
            for row in rows
        ]

    candidates = [
        "/data/data/com.android.providers.telephony/databases/mmssms.db",
        "/data/user_de/0/com.android.providers.telephony/databases/mmssms.db",
    ]
    with secure_temp_dir(prefix="dfs-sms-") as d:
        for remote in candidates:
            local = d / "mmssms.db"
            try:
                devices.pull(serial, remote, local, timeout_s=90.0)
            except Exception:
                log.debug("sms_db_pull_failed", exc_info=True, serial=serial, remote_path=remote)
                continue
            if not local.exists() or local.stat().st_size == 0:
                continue
            try:
                return _parse_mmssms_db(local, limit)
            except sqlite3.Error:
                log.debug(
                    "sms_db_parse_failed", exc_info=True, serial=serial, local_path=str(local)
                )
                continue

    raise DeviceError("Unable to extract SMS database")
