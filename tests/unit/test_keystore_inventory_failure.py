"""A keystore database that could not be read is not a device with no keys.

``parse_keystore2_sqlite`` ended in ``except Exception: return []``, so a
truncated or half-written ``keystore2.sqlite`` produced the same inventory as a
database whose ``keyentry`` table was genuinely empty — and the report said
"0 hardware-backed keys" about a file it never parsed.
"""

from __future__ import annotations

import pathlib
import sqlite3

from dfs.core.acquisition import AcquisitionLog
from dfs.core.exceptions import DeviceError
from dfs.modules.credentials._keystore_inventory import parse_keystore2_sqlite
from dfs.modules.credentials.keystore import inspect_keystore

#: The SQLite magic followed by garbage: enough to pass a size check, not enough
#: to read a schema.
_CORRUPT_DATABASE = b"SQLite format 3\x00" + b"\x00" * 200


class _FakeDevices:
    """A rooted device that serves one pulled database and one listing line."""

    def __init__(self, payload: bytes | None) -> None:
        self._payload = payload

    def has_root(self, serial: str) -> bool:
        return True

    def pull(
        self, serial: str, remote_path: str, local_path: pathlib.Path, timeout_s: float = 0.0
    ) -> None:
        if self._payload is None:
            raise PermissionError("permission denied")
        local_path.parent.mkdir(parents=True, exist_ok=True)
        local_path.write_bytes(self._payload)

    def shell(self, serial: str, command: str, timeout_s: float = 0.0) -> str:
        # A readable listing keeps the inventory from becoming the "nothing at
        # all" case, so the status under test is the database read alone.
        return "entry1\n"


def _empty_keystore_bytes(tmp_path: pathlib.Path) -> bytes:
    """Return a real keystore2-shaped database with no rows in ``keyentry``."""
    source = tmp_path / "source.sqlite"
    con = sqlite3.connect(source)
    try:
        con.execute(
            "CREATE TABLE keyentry ("
            "id INTEGER PRIMARY KEY, alias TEXT, domain INTEGER, "
            "namespace INTEGER, sec_level INTEGER)"
        )
        con.commit()
    finally:
        con.close()
    return source.read_bytes()


def test_a_corrupt_database_is_recorded_instead_of_silently_empty(
    tmp_path: pathlib.Path,
) -> None:
    database = tmp_path / "keystore2.sqlite"
    database.write_bytes(_CORRUPT_DATABASE)
    log = AcquisitionLog(subject="test")

    assert parse_keystore2_sqlite(database, log=log) == []
    assert log.failed, "a database that cannot be read must leave a record"
    # The magic passes, so the failure surfaces when the schema is read. What
    # matters is that the record names the step and the SQLite error rather than
    # disappearing into an empty list.
    assert log.errors[0].operation == "inspect keystore2 schema", log.errors
    assert "not a database" in log.errors[0].error, log.errors


def test_a_readable_database_with_no_rows_is_empty_not_failed(
    tmp_path: pathlib.Path,
) -> None:
    database = tmp_path / "keystore2.sqlite"
    database.write_bytes(_empty_keystore_bytes(tmp_path))
    log = AcquisitionLog(subject="test")

    assert parse_keystore2_sqlite(database, log=log) == []
    assert not log.failed, "no keys is an answer, not a failure"


def test_inspect_keystore_reports_an_unreadable_database_as_failed() -> None:
    inventory = inspect_keystore(_FakeDevices(_CORRUPT_DATABASE), "SERIAL")  # type: ignore[arg-type]

    assert inventory.listings, "the listing read did succeed"
    assert inventory.key_entries == []
    assert inventory.status == "failed"
    assert inventory.acquisition_errors


def test_inspect_keystore_reports_a_readable_empty_database_as_empty(
    tmp_path: pathlib.Path,
) -> None:
    inventory = inspect_keystore(  # type: ignore[arg-type]
        _FakeDevices(_empty_keystore_bytes(tmp_path)), "SERIAL"
    )

    assert inventory.key_entries == []
    assert inventory.status == "empty"
    assert inventory.acquisition_errors == []


def test_inspect_keystore_records_a_failed_pull() -> None:
    inventory = inspect_keystore(_FakeDevices(None), "SERIAL")  # type: ignore[arg-type]

    assert inventory.status == "failed"
    assert any(
        "pull keystore2 database" in entry["operation"] for entry in inventory.acquisition_errors
    ), inventory.acquisition_errors


class _AbsentDatabaseDevices:
    """A device with no Keystore 2.0 database at all, which adb says out loud."""

    def has_root(self, serial: str) -> bool:
        return True

    def pull(
        self, serial: str, remote_path: str, local_path: pathlib.Path, timeout_s: float = 0.0
    ) -> None:
        raise DeviceError(
            f"adb: error: failed to stat remote object '{remote_path}': No such file or directory"
        )

    def shell(self, serial: str, command: str, timeout_s: float = 0.0) -> str:
        # The legacy directory is readable, so this is not the "nothing at all" case.
        return "entry1\n"


def test_a_device_without_a_keystore2_database_is_absent_not_failed() -> None:
    """A device with no such file has no keys to miss.

    Anything before Android 8 has no ``keystore2.sqlite``, and adb says so. That
    is knowledge of absence, not an unread source: recording it made a complete
    inventory read as partial — the mirror of the defect the status was added to
    fix, in the other direction.
    """
    inventory = inspect_keystore(_AbsentDatabaseDevices(), "SERIAL")  # type: ignore[arg-type]

    assert inventory.listings, "the legacy listing was read"
    assert inventory.key_entries == []
    assert inventory.status == "empty"
    assert inventory.acquisition_errors == []


class _DeniedDatabaseDevices(_AbsentDatabaseDevices):
    """A rooted pull that the device refused rather than a file that is absent."""

    def pull(
        self, serial: str, remote_path: str, local_path: pathlib.Path, timeout_s: float = 0.0
    ) -> None:
        raise DeviceError(
            f"adb: error: failed to stat remote object '{remote_path}': Permission denied"
        )


def test_a_refused_pull_is_still_a_failure() -> None:
    """Only absence is an answer; permission is a read that did not happen."""
    inventory = inspect_keystore(_DeniedDatabaseDevices(), "SERIAL")  # type: ignore[arg-type]

    assert inventory.status == "failed"
    assert [entry["operation"] for entry in inventory.acquisition_errors] == [
        "pull keystore2 database"
    ]
