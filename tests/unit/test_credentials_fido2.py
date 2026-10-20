import pathlib

import pytest

from dfs.core.exceptions import DeviceError
from dfs.modules.credentials.fido2 import find_passkey_artifacts, pull_passkey_artifacts


class _FakeAdb:
    def __init__(self) -> None:
        self.shell_cmds: list[str] = []

    def shell(self, serial: str, cmd: str, timeout_s: float = 0.0) -> str:
        self.shell_cmds.append(cmd)
        if "find /data" in cmd:
            return "/data/data/com.example/fido_db\n"
        return ""

    def pull(self, serial: str, remote: str, local: pathlib.Path, timeout_s: float = 0.0) -> None:
        local.write_bytes(b"artifact")


class _FakeDevices:
    def __init__(self, *, root: bool) -> None:
        self._adb = _FakeAdb()
        self._root = root

    def shell(self, serial: str, cmd: str, timeout_s: float = 0.0) -> str:
        return self._adb.shell(serial, cmd, timeout_s=timeout_s)

    def pull(self, serial: str, remote: str, local: pathlib.Path, timeout_s: float = 0.0) -> None:
        return self._adb.pull(serial, remote, local, timeout_s=timeout_s)

    def has_root(self, serial: str) -> bool:
        return bool(self._root)


def test_find_passkey_artifacts_requires_root() -> None:
    devices = _FakeDevices(root=False)
    with pytest.raises(DeviceError):
        find_passkey_artifacts(devices, "SERIAL")  # type: ignore[arg-type]


def test_pull_passkey_artifacts_writes_files(tmp_path: pathlib.Path) -> None:
    devices = _FakeDevices(root=True)
    out_dir = tmp_path / "passkeys"
    rows = pull_passkey_artifacts(devices, "SERIAL", output_dir=out_dir, limit=10)  # type: ignore[arg-type]
    assert len(rows) == 1
    assert rows[0].local_path is not None
    p = pathlib.Path(rows[0].local_path)
    assert p.exists()
    assert p.read_bytes() == b"artifact"


def test_parse_passkeys_from_sqlite(tmp_path: pathlib.Path) -> None:
    import sqlite3

    from dfs.modules.credentials.fido2 import parse_passkeys_from_sqlite

    db_file = tmp_path / "web_data.sqlite"
    conn = sqlite3.connect(str(db_file))
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE webauthn_credentials (
            credential_id BLOB,
            rp_id TEXT,
            user_id BLOB,
            user_name TEXT,
            user_display_name TEXT,
            sign_count INTEGER,
            date_created INTEGER
        )
        """
    )
    cur.execute(
        """
        INSERT INTO webauthn_credentials VALUES (
            ?, ?, ?, ?, ?, ?, ?
        )
        """,
        (
            b"\x01\x02\x03\x04\xaa\xbb",
            "github.com",
            b"user123",
            "octocat",
            "Mona Lisa",
            42,
            1710000000,
        ),
    )
    conn.commit()
    conn.close()

    records = parse_passkeys_from_sqlite(db_file)
    assert len(records) == 1
    rec = records[0]
    assert rec.rp_id == "github.com"
    assert rec.user_name == "octocat"
    assert rec.user_display_name == "Mona Lisa"
    assert rec.credential_id_hex == "01020304aabb"
    assert rec.sign_count == 42
    assert "2024" in str(rec.created_date)


def test_find_passkey_artifacts_targeted_prioritization() -> None:
    class _TargetedAdb:
        def shell(self, serial: str, cmd: str, timeout_s: float = 0.0) -> str:
            if "TARGETED_PASSKEY_PATHS" in cmd or "for p in" in cmd:
                return "/data/data/com.android.chrome/app_chrome/Default/Web Data\n"
            if "find /data" in cmd:
                return "/data/data/com.android.chrome/app_chrome/Default/Web Data\n/data/misc/other_fido\n"
            return ""

    class _TargetedDevices:
        def __init__(self) -> None:
            self._adb = _TargetedAdb()

        def shell(self, serial: str, cmd: str, timeout_s: float = 0.0) -> str:
            return self._adb.shell(serial, cmd, timeout_s=timeout_s)

        def has_root(self, serial: str) -> bool:
            return True

    res = find_passkey_artifacts(_TargetedDevices(), "SERIAL", limit=10)  # type: ignore[arg-type]
    assert len(res) == 2
    assert res[0] == "/data/data/com.android.chrome/app_chrome/Default/Web Data"
    assert res[1] == "/data/misc/other_fido"
