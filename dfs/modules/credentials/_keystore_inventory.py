import pathlib
import sqlite3
from typing import Any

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


def parse_keystore2_sqlite(path: pathlib.Path) -> list[dict[str, Any]]:
    """Extract structured key entries and security levels from Keystore 2.0 SQLite database."""
    if not path.exists() or path.stat().st_size == 0:
        return []
    out: list[dict[str, Any]] = []
    con = sqlite3.connect(str(path))
    try:
        cur = con.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='keyentry'")
        if not cur.fetchone():
            return []

        cur.execute("PRAGMA table_info(keyentry)")
        cols = {row[1].lower() for row in cur.fetchall()}
        if "alias" not in cols:
            return []

        sec_col = (
            "sec_level"
            if "sec_level" in cols
            else ("security_level" if "security_level" in cols else "NULL")
        )
        domain_col = "domain" if "domain" in cols else "NULL"
        ns_col = "namespace" if "namespace" in cols else "NULL"

        cur.execute(
            f"SELECT alias, {domain_col}, {ns_col}, {sec_col} FROM keyentry WHERE alias IS NOT NULL"
        )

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

        for alias, domain, namespace, sec_level in cur.fetchall():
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
    except Exception:
        return []
    finally:
        con.close()
    return out
