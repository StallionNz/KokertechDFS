from __future__ import annotations

import dataclasses

from dfs.core.acquisition import AcquisitionLog
from dfs.core.device import DeviceManager
from dfs.core.exceptions import DeviceError
from dfs.core.logging import get_logger
from dfs.core.security import secure_temp_dir
from dfs.modules.credentials._keystore_inventory import (
    KEYSTORE2_DB_PATH,
    KEYSTORE_CANDIDATE_PATHS,
    parse_keystore2_sqlite,
    parse_keystore_listing,
)

log = get_logger()


@dataclasses.dataclass(frozen=True)
class KeystoreListing:
    path: str
    entries: list[str]


@dataclasses.dataclass(frozen=True)
class KeystoreKeyEntry:
    alias: str
    domain: str
    namespace: int
    security_level: str
    hardware_backed: bool = True


@dataclasses.dataclass(frozen=True)
class KeystoreInventory:
    """What the keystore inspection could read.

    ``status`` describes the Keystore 2.0 database read: ``ok`` (keys read),
    ``empty`` (read, and there were genuinely no key entries) or ``failed`` (not
    read). It exists so "0 hardware-backed keys" cannot be read as a fact about
    the device when the file behind it was never parsed.
    """

    serial: str
    listings: list[KeystoreListing]
    candidate_paths: list[str]
    status: str
    key_entries: list[KeystoreKeyEntry] = dataclasses.field(default_factory=list)
    acquisition_errors: list[dict[str, str]] = dataclasses.field(default_factory=list)


def inspect_keystore(devices: DeviceManager, serial: str) -> KeystoreInventory:
    if not devices.has_root(serial):
        raise DeviceError("Root required to inspect keystore")
    out: list[KeystoreListing] = []
    key_entries: list[KeystoreKeyEntry] = []
    acquisitions = AcquisitionLog(subject="keystore_inventory")

    # Attempt Keystore 2.0 SQLite database pull and inspection
    with secure_temp_dir(prefix="dfs-keystore2-") as tmp_dir:
        local_db = tmp_dir / "keystore2.sqlite"
        try:
            devices.pull(serial, KEYSTORE2_DB_PATH, local_db, timeout_s=30.0)
            if local_db.exists() and local_db.stat().st_size > 0:
                raw_entries = parse_keystore2_sqlite(local_db, log=acquisitions)
                key_entries = [KeystoreKeyEntry(**e) for e in raw_entries]
            else:
                acquisitions.record(
                    source=KEYSTORE2_DB_PATH,
                    operation="pull keystore2 database",
                    error=FileNotFoundError("the pull produced no database file"),
                )
        except Exception as exc:
            log.debug("keystore2_sqlite_pull_failed", exc_info=True, serial=serial)
            acquisitions.record(
                source=KEYSTORE2_DB_PATH, operation="pull keystore2 database", error=exc
            )

    for path in KEYSTORE_CANDIDATE_PATHS:
        try:
            raw = devices.shell(serial, f"ls -1 {path} 2>/dev/null || true", timeout_s=30.0)
        except Exception as exc:
            log.debug("keystore_ls_failed", exc_info=True, serial=serial, path=path)
            acquisitions.record(source=path, operation="list keystore directory", error=exc)
            continue
        entries = parse_keystore_listing(raw)
        if entries:
            out.append(KeystoreListing(path=path, entries=entries))
    if not out and not key_entries:
        raise DeviceError("No keystore directories found or accessible")
    return KeystoreInventory(
        serial=serial,
        listings=out,
        candidate_paths=list(KEYSTORE_CANDIDATE_PATHS),
        status=acquisitions.status(found=bool(key_entries)).value,
        key_entries=key_entries,
        acquisition_errors=acquisitions.as_dicts(),
    )


def list_keystore(devices: DeviceManager, serial: str) -> list[KeystoreListing]:
    return inspect_keystore(devices, serial).listings
