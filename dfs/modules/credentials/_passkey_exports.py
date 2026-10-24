from __future__ import annotations

import dataclasses
import pathlib
import re
from datetime import UTC, datetime
from typing import Any

from dfs.core.acquisition import AcquisitionLog
from dfs.core.shell import shell_quote
from dfs.core.sqlite_io import open_evidence_db, quote_identifier

#: Kept as a module attribute for the callers that import it by this name; the
#: one implementation is in :mod:`dfs.core.shell`.
sh_quote = shell_quote

TARGETED_PASSKEY_PATHS: tuple[str, ...] = (
    "/data/data/com.google.android.gms/databases/fido_credential.db",
    "/data/data/com.google.android.gms/databases/passkeys.db",
    "/data/data/com.google.android.gms/databases/credentials.db",
    "/data/data/com.android.chrome/app_chrome/Default/Web Data",
    "/data/data/org.chromium.chrome/app_chrome/Default/Web Data",
    "/data/data/com.chrome.beta/app_chrome/Default/Web Data",
    "/data/data/com.chrome.canary/app_chrome/Default/Web Data",
    "/data/data/com.brave.browser/app_chrome/Default/Web Data",
    "/data/data/com.microsoft.emmx/app_chrome/Default/Web Data",
)


def safe_passkey_filename(remote_path: str) -> str:
    cleaned = remote_path.strip("/").replace("/", "_")
    return cleaned or "passkey_artifact"


@dataclasses.dataclass(frozen=True)
class PasskeyRecord:
    rp_id: str
    user_name: str | None = None
    user_display_name: str | None = None
    credential_id_hex: str | None = None
    sign_count: int | None = None
    created_date: str | None = None
    source_path: str = ""


_RE_RP = re.compile(r"^(rp_?id|relying_?party(_?id)?|rp)$", re.IGNORECASE)
_RE_USER_NAME = re.compile(r"^(user_?name|account_?name|username|name)$", re.IGNORECASE)
_RE_USER_DISP = re.compile(r"^(user_?display_?name|display_?name)$", re.IGNORECASE)
_RE_CRED_ID = re.compile(r"^(credential_?id|cred_?id|key_?handle|key_?id|id)$", re.IGNORECASE)
_RE_SIGN = re.compile(r"^(sign_?count|counter|signature_?count)$", re.IGNORECASE)
_RE_DATE = re.compile(r"^(date_?created|created_?(at|time|timestamp|date)?)$", re.IGNORECASE)


def _format_timestamp(val: Any) -> str:
    if isinstance(val, (int, float)):
        # Chrome microsecond epoch (since 1601-01-01)
        if val > 11_644_473_600_000_000:
            unix_sec = (val - 11_644_473_600_000_000) / 1_000_000.0
            try:
                return datetime.fromtimestamp(unix_sec, tz=UTC).isoformat()
            except (ValueError, OverflowError, OSError):
                return str(val)
        # Milliseconds epoch
        if val > 1_000_000_000_000:
            try:
                return datetime.fromtimestamp(val / 1000.0, tz=UTC).isoformat()
            except (ValueError, OverflowError, OSError):
                return str(val)
        # Unix seconds epoch (e.g., between 2000 and 2050)
        if 946_684_800 <= val <= 2_524_608_000:
            try:
                return datetime.fromtimestamp(val, tz=UTC).isoformat()
            except (ValueError, OverflowError, OSError):
                return str(val)
    return str(val)


def parse_passkeys_from_sqlite(
    db_path: pathlib.Path | str, *, log: AcquisitionLog | None = None
) -> list[PasskeyRecord]:
    """Return the passkey records in *db_path*.

    Args:
        db_path: The exported database (a file this function only reads).
        log: Optional acquisition log. When given, a database that could not be
            read is recorded instead of silently yielding no records — the two
            are different answers and the caller decides which it has.
    """
    p = pathlib.Path(db_path)
    if not p.is_file() or p.stat().st_size < 100:
        return []

    def record(operation: str, error: BaseException) -> None:
        if log is not None:
            log.record(source=str(p), operation=operation, error=error)

    # Fast magic check for SQLite format 3
    try:
        with open(p, "rb") as f:
            header = f.read(16)
            if not header.startswith(b"SQLite format 3\x00"):
                return []
    except Exception as exc:
        record("read database header", exc)
        return []

    records: list[PasskeyRecord] = []
    try:
        conn = open_evidence_db(p)
    except Exception as exc:
        # A database that will not open read-only is an acquisition failure, not
        # a reason to open evidence for writing: the fallback that used to be
        # here let SQLite journal-recover the export into a different file than
        # the one that was hashed.
        record("open database", exc)
        return []

    try:
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cur.fetchall()]

        for tbl in tables:
            try:
                # Table and column names come from the evidence database, so
                # they are quoted rather than trusted.
                cur.execute(f"PRAGMA table_info({quote_identifier(tbl)})")
                col_rows = cur.fetchall()
            except Exception as exc:
                # A table that cannot be inspected is a source that was not read;
                # skipping it silently shrank the result without saying so.
                record(f"inspect table {tbl}", exc)
                continue

            cols = {row[1].lower(): row[1] for row in col_rows}
            rp_col = next((cols[c] for c in cols if _RE_RP.match(c)), None)
            if not rp_col:
                continue

            user_name_col = next((cols[c] for c in cols if _RE_USER_NAME.match(c)), None)
            user_disp_col = next((cols[c] for c in cols if _RE_USER_DISP.match(c)), None)
            cred_id_col = next((cols[c] for c in cols if _RE_CRED_ID.match(c)), None)
            sign_col = next((cols[c] for c in cols if _RE_SIGN.match(c)), None)
            date_col = next((cols[c] for c in cols if _RE_DATE.match(c)), None)

            select_cols = [quote_identifier(rp_col)]
            col_map: dict[str, str] = {"rp": rp_col}
            if user_name_col and user_name_col != rp_col:
                select_cols.append(quote_identifier(user_name_col))
                col_map["user_name"] = user_name_col
            if user_disp_col and user_disp_col != rp_col:
                select_cols.append(quote_identifier(user_disp_col))
                col_map["user_disp"] = user_disp_col
            if cred_id_col and cred_id_col != rp_col:
                select_cols.append(quote_identifier(cred_id_col))
                col_map["cred_id"] = cred_id_col
            if sign_col and sign_col != rp_col:
                select_cols.append(quote_identifier(sign_col))
                col_map["sign"] = sign_col
            if date_col and date_col != rp_col:
                select_cols.append(quote_identifier(date_col))
                col_map["date"] = date_col

            try:
                cur.execute(f"SELECT {', '.join(select_cols)} FROM {quote_identifier(tbl)}")
                rows = cur.fetchall()
            except Exception:
                continue

            # Build col index lookup
            col_indices = {name: idx for idx, name in enumerate(col_map.keys())}
            for r in rows:
                rp_val = r[col_indices["rp"]]
                if not rp_val:
                    continue
                rp_str = str(rp_val).strip()
                if not rp_str:
                    continue

                uname_str = (
                    str(r[col_indices["user_name"]]).strip()
                    if "user_name" in col_indices and r[col_indices["user_name"]] is not None
                    else None
                )
                udisp_str = (
                    str(r[col_indices["user_disp"]]).strip()
                    if "user_disp" in col_indices and r[col_indices["user_disp"]] is not None
                    else None
                )

                cred_hex: str | None = None
                if "cred_id" in col_indices:
                    raw_cred = r[col_indices["cred_id"]]
                    if isinstance(raw_cred, (bytes, bytearray)):
                        cred_hex = raw_cred.hex()
                    elif raw_cred is not None:
                        cred_hex = str(raw_cred)

                sign_val: int | None = None
                if "sign" in col_indices and r[col_indices["sign"]] is not None:
                    try:
                        sign_val = int(r[col_indices["sign"]])
                    except (ValueError, TypeError):
                        sign_val = None

                date_val: str | None = None
                if "date" in col_indices and r[col_indices["date"]] is not None:
                    date_val = _format_timestamp(r[col_indices["date"]])

                records.append(
                    PasskeyRecord(
                        rp_id=rp_str,
                        user_name=uname_str,
                        user_display_name=udisp_str,
                        credential_id_hex=cred_hex,
                        sign_count=sign_val,
                        created_date=date_val,
                        source_path=str(p),
                    )
                )
    except Exception as exc:
        # Was `except Exception: pass`: every record collected so far was returned
        # as if the parse had completed.
        record("parse passkeys", exc)
    finally:
        try:
            conn.close()
        except Exception:  # noqa: S110 — best-effort; the records are already read
            # Deliberately swallowed: closing a read-only handle cannot lose data,
            # and a close error is not an unread source.
            pass

    return records
