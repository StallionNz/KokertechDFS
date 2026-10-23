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

#: The wording adb uses for a remote path that is not there. A device with no
#: Keystore 2.0 database (anything before Android 8) has no file to read, which
#: is knowledge of absence rather than an unread source: recording it made a
#: complete inventory read as partial. ``OSError`` is excluded on purpose — a
#: missing ``adb`` binary also says "No such file or directory", and that is a
#: failed read, not a fact about the device.
_MISSING_REMOTE_MARKERS = ("no such file or directory", "does not exist")


def _is_absent_on_device(error: BaseException) -> bool:
    """Return True when *error* means the path does not exist on the device.

    Only absence qualifies. ``failed to stat remote object`` is deliberately not
    a marker: adb prints it for a denied path too, and a refused read is exactly
    the case this inventory exists to report.
    """
    if isinstance(error, OSError):
        return False
    text = str(error).lower()
    return any(marker in text for marker in _MISSING_REMOTE_MARKERS)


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
    ``empty`` (read, and there were genuinely no key entries — including a device
    that has no Keystore 2.0 database at all, which is an answer about the device)
    or ``failed`` (not read). It exists so "0 hardware-backed keys" cannot be read
    as a fact about the device when the file behind it was never parsed.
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
            if _is_absent_on_device(exc):
                # The file is not on this device: nothing was left unread.
                log.debug("keystore2_sqlite_absent", serial=serial, error=str(exc))
            else:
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
