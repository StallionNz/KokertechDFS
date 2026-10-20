import pathlib
import sqlite3

import pytest


class _FakeAdb:
    def __init__(self) -> None:
        self.pulled: list[tuple[str, str]] = []
        self.shell_calls: list[str] = []

    def pull(
        self, serial: str, remote_path: str, local_path: pathlib.Path, timeout_s: float = 0.0
    ) -> None:
        self.pulled.append((serial, remote_path))
        local_path.parent.mkdir(parents=True, exist_ok=True)
        if remote_path.endswith("WifiConfigStore.xml"):
            local_path.write_text(
                '<WifiConfigStoreData><Network><WifiConfiguration><string name="SSID">"Home"</string>'
                '<string name="PreSharedKey">"pw"</string><string name="KeyMgmt">WPA_PSK</string>'
                "</WifiConfiguration></Network></WifiConfigStoreData>",
                encoding="utf-8",
            )
        elif remote_path.endswith("wpa_supplicant.conf"):
            local_path.write_text('network={\nssid="Cafe"\npsk="1234"\n}\n', encoding="utf-8")
        elif remote_path.endswith("/data/system/gesture.key"):
            local_path.write_bytes(b"\x00" * 20)
        else:
            local_path.write_bytes(b"x")

    def shell(self, serial: str, command: str, timeout_s: float = 0.0) -> str:
        self.shell_calls.append(command)
        if "ls -1 /data/misc/keystore" in command:
            return "entry1\nentry2\n"
        return ""

    def has_su(self, serial: str) -> bool:
        return True

    def getprop(self, serial: str) -> dict[str, str]:
        return {}


class _FakeDevices:
    def __init__(self) -> None:
        self._adb = _FakeAdb()

    def pull(
        self, serial: str, remote_path: str, local_path: pathlib.Path, timeout_s: float = 0.0
    ) -> None:
        return self._adb.pull(serial, remote_path, local_path, timeout_s=timeout_s)

    def shell(self, serial: str, command: str, timeout_s: float = 0.0) -> str:
        return self._adb.shell(serial, command, timeout_s=timeout_s)

    def has_root(self, serial: str) -> bool:
        return True


def test_extract_wifi_passwords_xml() -> None:
    from dfs.modules.credentials.wifi import extract_wifi_passwords

    dev = _FakeDevices()
    creds = extract_wifi_passwords(dev, "SERIAL")  # type: ignore[arg-type]
    assert creds[0].ssid == "Home"
    assert creds[0].psk == "pw"


def test_extract_wifi_passwords_wpa_conf(monkeypatch) -> None:
    from dfs.modules.credentials import wifi as wifi_mod

    dev = _FakeDevices()
    orig_pull = dev.pull

    def pull(
        serial: str, remote_path: str, local_path: pathlib.Path, timeout_s: float = 0.0
    ) -> None:
        if remote_path.endswith("WifiConfigStore.xml"):
            raise RuntimeError("no")
        return orig_pull(serial, remote_path, local_path, timeout_s=timeout_s)

    monkeypatch.setattr(dev, "pull", pull)
    creds = wifi_mod.extract_wifi_passwords(dev, "SERIAL")  # type: ignore[arg-type]
    assert creds[0].ssid == "Cafe"
    assert creds[0].psk == "1234"


def test_gesture_key_pull_requires_nonempty(tmp_path) -> None:
    from dfs.modules.credentials.gesture import GestureKeyNotFound, pull_gesture_key

    dev = _FakeDevices()
    p = pull_gesture_key(dev, "SERIAL", tmp_path)  # type: ignore[arg-type]
    assert p.exists()

    def pull_empty(
        serial: str, remote_path: str, local_path: pathlib.Path, timeout_s: float = 0.0
    ) -> None:
        local_path.parent.mkdir(parents=True, exist_ok=True)
        local_path.write_bytes(b"")

    dev.pull = pull_empty  # type: ignore[method-assign]
    with pytest.raises(GestureKeyNotFound):
        pull_gesture_key(dev, "SERIAL", tmp_path)  # type: ignore[arg-type]


def test_list_keystore() -> None:
    from dfs.modules.credentials.keystore import list_keystore

    dev = _FakeDevices()
    rows = list_keystore(dev, "SERIAL")  # type: ignore[arg-type]
    assert rows[0].entries == ["entry1", "entry2"]


def test_crack_password_with_rules_fallback(tmp_path) -> None:
    dfs_core = pytest.importorskip("dfs.dfs_core")
    from dfs.modules.credentials.password import crack_password_with_rules

    wl = tmp_path / "w.txt"
    wl.write_text("Secret\n", encoding="utf-8")
    target = dfs_core.sha256_hex(b"Secret7")
    found = crack_password_with_rules(target, "sha256", wl, max_suffix=10)
    assert found == "Secret7"


def test_crack_password_with_rules_leetspeak(tmp_path, monkeypatch) -> None:
    dfs_core = pytest.importorskip("dfs.dfs_core")
    from dfs.modules.credentials.password import crack_password_with_rules

    wl = tmp_path / "w2.txt"
    wl.write_text("test\n", encoding="utf-8")
    target = dfs_core.sha256_hex(b"73$7")
    monkeypatch.setattr(
        dfs_core,
        "dictionary_attack_rules",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("x")),
    )
    found = crack_password_with_rules(target, "sha256", wl, max_suffix=0)
    assert found == "73$7"


def test_crack_password_with_rules_suffix_loop(tmp_path, monkeypatch) -> None:
    dfs_core = pytest.importorskip("dfs.dfs_core")
    from dfs.modules.credentials.password import crack_password_with_rules

    wl = tmp_path / "w3.txt"
    wl.write_text("test\n", encoding="utf-8")
    target = dfs_core.sha256_hex(b"test5")
    monkeypatch.setattr(
        dfs_core,
        "dictionary_attack_rules",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("x")),
    )
    found = crack_password_with_rules(target, "sha256", wl, max_suffix=6)
    assert found == "test5"


def test_recover_gesture_from_keyfile_and_device(tmp_path) -> None:
    dfs_core = pytest.importorskip("dfs.dfs_core")
    from dfs.modules.credentials.gesture import recover_gesture, recover_gesture_from_keyfile

    key_bytes = bytes.fromhex(dfs_core.sha1_hex(bytes([0, 1, 2, 3])))
    p = tmp_path / "gesture.key"
    p.write_bytes(key_bytes)
    assert recover_gesture_from_keyfile(p) == "1-2-3-4"

    class _Adb:
        def pull(
            self, serial: str, remote_path: str, local_path: pathlib.Path, timeout_s: float = 0.0
        ) -> None:
            local_path.parent.mkdir(parents=True, exist_ok=True)
            local_path.write_bytes(key_bytes)

    class _Dev:
        _adb = _Adb()

        def pull(
            self, serial: str, remote_path: str, local_path: pathlib.Path, timeout_s: float = 0.0
        ) -> None:
            return self._adb.pull(serial, remote_path, local_path, timeout_s=timeout_s)

        def has_root(self, serial: str) -> bool:
            return True

    assert recover_gesture(_Dev(), "SER") == "1-2-3-4"  # type: ignore[arg-type]


def test_parse_keystore2_sqlite(tmp_path: pathlib.Path) -> None:
    import sqlite3

    from dfs.modules.credentials._keystore_inventory import parse_keystore2_sqlite

    db_file = tmp_path / "keystore2.sqlite"
    con = sqlite3.connect(str(db_file))
    cur = con.cursor()
    cur.execute(
        "CREATE TABLE keyentry (id INTEGER PRIMARY KEY, key_type INTEGER, domain INTEGER, namespace INTEGER, alias TEXT, sec_level INTEGER)"
    )
    cur.execute("INSERT INTO keyentry VALUES (1, 1, 0, 10123, 'com.example.app.auth_key', 1)")
    cur.execute("INSERT INTO keyentry VALUES (2, 1, 0, 10123, 'com.example.app.strongbox_key', 2)")
    cur.execute("INSERT INTO keyentry VALUES (3, 1, 0, 1000, 'master_key', 0)")
    con.commit()
    con.close()

    entries = parse_keystore2_sqlite(db_file)
    assert len(entries) == 3
    assert entries[0]["alias"] == "com.example.app.auth_key"
    assert entries[0]["security_level"] == "TrustedEnvironment"
    assert entries[0]["hardware_backed"] is True
    assert entries[1]["security_level"] == "StrongBox"
    assert entries[1]["hardware_backed"] is True
    assert entries[2]["security_level"] == "Software"
    assert entries[2]["hardware_backed"] is False


def test_audit_lockscreen_security_legacy(tmp_path: pathlib.Path) -> None:
    from dfs.modules.credentials.pin import audit_lockscreen_security

    db_path = tmp_path / "locksettings.db"
    con = sqlite3.connect(str(db_path))
    con.execute("CREATE TABLE locksettings (name TEXT, value TEXT)")
    con.execute("INSERT INTO locksettings VALUES ('lockscreen.password_type', '262144')")
    con.execute("INSERT INTO locksettings VALUES ('lockscreen.disabled', '0')")
    con.commit()
    con.close()

    class _LegacyDevice:
        def has_root(self, serial: str) -> bool:
            return True

        def pull(
            self, serial: str, remote_path: str, local_path: pathlib.Path, timeout_s: float = 0.0
        ) -> None:
            if remote_path.endswith("locksettings.db"):
                local_path.write_bytes(db_path.read_bytes())

        def shell(self, serial: str, cmd: str, timeout_s: float = 0.0) -> str:
            return "HAS_PWD_KEY\n0\n"

    audit = audit_lockscreen_security(_LegacyDevice(), "SERIAL")  # type: ignore[arg-type]
    assert audit.lockscreen_type == "PIN"
    assert audit.credential_version == "legacy_sha1"
    assert audit.has_legacy_key is True
    assert audit.has_gatekeeper_key is False
    assert audit.is_disabled is False
    assert "recover_pin" in audit.recommendation


def test_audit_lockscreen_security_synthetic_password(tmp_path: pathlib.Path) -> None:
    from dfs.modules.credentials.pin import audit_lockscreen_security

    db_path = tmp_path / "locksettings.db"
    con = sqlite3.connect(str(db_path))
    con.execute("CREATE TABLE locksettings (name TEXT, value TEXT)")
    con.execute("INSERT INTO locksettings VALUES ('lockscreen.password_type', '327680')")
    con.commit()
    con.close()

    class _ModernDevice:
        def has_root(self, serial: str) -> bool:
            return True

        def pull(
            self, serial: str, remote_path: str, local_path: pathlib.Path, timeout_s: float = 0.0
        ) -> None:
            if remote_path.endswith("locksettings.db"):
                local_path.write_bytes(db_path.read_bytes())

        def shell(self, serial: str, cmd: str, timeout_s: float = 0.0) -> str:
            return "HAS_GK_PWD\n4\n"

    audit = audit_lockscreen_security(_ModernDevice(), "SERIAL")  # type: ignore[arg-type]
    assert audit.lockscreen_type == "PASSWORD"
    assert audit.credential_version == "synthetic_password"
    assert audit.spblob_count == 4
    assert audit.has_gatekeeper_key is True
    assert "Synthetic Password" in audit.recommendation
