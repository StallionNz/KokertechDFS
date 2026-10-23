import pathlib
import sqlite3
from typing import Any

from dfs.core.acquisition import AcquisitionLog
from dfs.core.sqlite_io import read_only_uri

KEYSTORE2_DB_PATH = "/data/misc/keystore2/keystore2.sqlite"

KEYSTORE_CANDIDATE_PATHS = [
    KEYSTORE2_DB_PATH,
    "/data/misc/keystore2",
    "/data/misc/keystore",
    "/data/misc/keystore/user_0",
    "/data/misc/keystore/user_10",
]


def parse_keystore_listing(raw: str) -> list[str]:
    return [line.strip() for line in raw.splitlines() if line.strip()]


def parse_keystore2_sqlite(
    path: pathlib.Path, *, log: AcquisitionLog | None = None
) -> list[dict[str, Any]]:
    """Extract structured key entries and security levels from a Keystore 2.0 database.

    A database that cannot be read and a database that holds no keys are
    different answers: this used to end in ``except Exception: return []``, so a
    truncated or half-written file was reported as "this device has no keys".

    Args:
        path: The pulled ``keystore2.sqlite`` (only ever read).
        log: Optional acquisition log. When given, every failed read is recorded
            there instead of silently producing an empty list.

    Returns:
        The key entries. Empty means the read succeeded and there were none, or a
        failure was recorded on *log*; the caller tells them apart with the log.
    """

    def record(operation: str, error: BaseException) -> None:
        if log is not None:
            log.record(source=str(path), operation=operation, error=error)

    if not path.exists():
        return []
    if path.stat().st_size == 0:
        record("read database", ValueError("keystore2 database is empty"))
        return []

    # Check the magic before opening: SQLite reports a non-database much later,
    # and the header is the first thing a truncated copy loses.
    try:
        with open(path, "rb") as handle:
            header = handle.read(16)
    except OSError as exc:
        record("read database header", exc)
        return []
    if not header.startswith(b"SQLite format 3\x00"):
        record(
            "read database header",
            ValueError("keystore2 database does not start with the SQLite header"),
        )
        return []

    out: list[dict[str, Any]] = []
    # Read-only: journal recovery on a read-write open would rewrite the export.
    try:
        con = sqlite3.connect(read_only_uri(path), uri=True)
    except Exception as exc:
        record("open database", exc)
        return []
    try:
        cur = con.cursor()
        try:
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='keyentry'")
            has_table = cur.fetchone()
        except Exception as exc:
            record("inspect keystore2 schema", exc)
            return []
        if not has_table:
            record(
                "inspect keystore2 schema",
                ValueError("keystore2 database has no keyentry table"),
            )
            return []

        try:
            cur.execute("PRAGMA table_info(keyentry)")
            cols = {row[1].lower() for row in cur.fetchall()}
        except Exception as exc:
            record("inspect keyentry columns", exc)
            return []
        if "alias" not in cols:
            record(
                "inspect keyentry columns",
                ValueError("keyentry table has no alias column"),
            )
            return []

        sec_col = (
            "sec_level"
            if "sec_level" in cols
            else ("security_level" if "security_level" in cols else "NULL")
        )
        domain_col = "domain" if "domain" in cols else "NULL"
        ns_col = "namespace" if "namespace" in cols else "NULL"

        try:
            cur.execute(
                f"SELECT alias, {domain_col}, {ns_col}, {sec_col} "
                "FROM keyentry WHERE alias IS NOT NULL"
            )
            rows = cur.fetchall()
        except Exception as exc:
            record("query keyentry rows", exc)
            return []

        sec_map = {
            0: "Software",
            1: "TrustedEnvironment",
            2: "StrongBox",
            "0": "Software",
            "1": "TrustedEnvironment",
            "2": "StrongBox",
        }

        domain_map = {
            0: "APP",
            1: "SELINUX",
            2: "KEY_ID",
            "0": "APP",
            "1": "SELINUX",
            "2": "KEY_ID",
        }

        for alias, domain, namespace, sec_level in rows:
            level_str = sec_map.get(
                sec_level, str(sec_level) if sec_level is not None else "Unknown"
            )
            d_str = domain_map.get(domain, str(domain) if domain is not None else "APP")
            is_hardware = level_str in ("TrustedEnvironment", "StrongBox")
            out.append(
                {
                    "alias": str(alias),
                    "domain": d_str,
                    "namespace": int(namespace) if isinstance(namespace, (int, float)) else 0,
                    "security_level": level_str,
                    "hardware_backed": is_hardware,
                }
            )
    except Exception as exc:
        record("parse keyentry rows", exc)
        return []
    finally:
        con.close()
    return out
