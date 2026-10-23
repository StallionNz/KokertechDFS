from __future__ import annotations

import dataclasses
import pathlib
import sqlite3

from dfs.core.acquisition import AcquisitionLog, AcquisitionStatus
from dfs.core.device import DeviceManager
from dfs.core.exceptions import DeviceError
from dfs.core.security import secure_temp_dir
from dfs.core.sqlite_io import read_only_uri


class PinDataNotFound(DeviceError):
    pass


@dataclasses.dataclass(frozen=True)
class PinRecovery:
    serial: str
    length: int
    pin: str
    salt: int
    password_key_sha1: str
    locksettings_db_path: pathlib.Path
    password_key_path: pathlib.Path


@dataclasses.dataclass(frozen=True)
class LockscreenSecurityAudit:
    serial: str
    lockscreen_type: str  # "PIN", "PASSWORD", "PATTERN", "NONE", "SWIPE", "UNKNOWN"
    is_disabled: bool
    credential_version: (
        str  # "legacy_sha1", "gatekeeper_scrypt", "synthetic_password", "none", "unknown"
    )
    has_legacy_key: bool
    has_gatekeeper_key: bool
    spblob_count: int
    locksettings_entries: dict[str, str]
    recommendation: str
    #: Whether both probes above were actually read, and what could not be read.
    #: Without these, a failed pull produced the same all-defaults audit as a
    #: device with no lock screen (scan finding F-4). No defaults on purpose: a
    #: new construction site has to state what happened.
    status: AcquisitionStatus
    acquisition_errors: list[dict[str, str]]


def _extract_salt_from_locksettings_db(db_path: pathlib.Path) -> int | None:
    if not db_path.exists() or db_path.stat().st_size == 0:
        return None
    # Read-only: journal recovery on a read-write open would rewrite the export.
    con = sqlite3.connect(read_only_uri(db_path), uri=True)
    try:
        cur = con.cursor()
        cur.execute("SELECT value FROM locksettings WHERE name = ?", ("lockscreen.password_salt",))
        row = cur.fetchone()
        if not row or row[0] is None:
            return None
        return int(row[0])
    finally:
        con.close()


def _extract_sha1_from_password_key(path: pathlib.Path) -> str | None:
    if not path.exists() or path.stat().st_size < 20:
        return None
    raw = path.read_bytes()
    sha1 = raw[:20]
    return sha1.hex()


def pull_locksettings_db(
    devices: DeviceManager, serial: str, out_dir: pathlib.Path
) -> pathlib.Path:
    target = out_dir / "locksettings.db"
    devices.pull(serial, "/data/system/locksettings.db", target, timeout_s=60.0)
    return target


def pull_password_key(devices: DeviceManager, serial: str, out_dir: pathlib.Path) -> pathlib.Path:
    target = out_dir / "password.key"
    devices.pull(serial, "/data/system/password.key", target, timeout_s=60.0)
    return target


def audit_lockscreen_security(devices: DeviceManager, serial: str) -> LockscreenSecurityAudit:
    if not devices.has_root(serial):
        raise DeviceError("Root required to audit lockscreen security")

    acquisitions = AcquisitionLog(subject="lockscreen_audit")
    locksettings_entries: dict[str, str] = {}
    with secure_temp_dir(prefix="dfs-lock-audit-") as d:
        db_path = d / "locksettings.db"
        try:
            devices.pull(serial, "/data/system/locksettings.db", db_path, timeout_s=30.0)
            if db_path.exists() and db_path.stat().st_size > 0:
                con = sqlite3.connect(read_only_uri(db_path), uri=True)
                try:
                    cur = con.cursor()
                    cur.execute("SELECT name, value FROM locksettings")
                    for row in cur.fetchall():
                        if row[0]:
                            locksettings_entries[str(row[0])] = (
                                str(row[1]) if row[1] is not None else ""
                            )
                finally:
                    con.close()
        except Exception as exc:
            # Was `except Exception: pass`, which made an unreadable
            # locksettings.db indistinguishable from a device with no lock
            # settings at all.
            acquisitions.record(
                source="/data/system/locksettings.db",
                operation="pull and select locksettings",
                error=exc,
            )

    has_legacy_pwd = False
    has_legacy_gesture = False
    has_gk_pwd = False
    has_gk_pattern = False
    spblob_count = 0

    try:
        probe_cmd = (
            'su -c "'
            "[ -f /data/system/password.key ] && echo HAS_PWD_KEY; "
            "[ -f /data/system/gesture.key ] && echo HAS_GESTURE_KEY; "
            "[ -f /data/system/gatekeeper.password.key ] && echo HAS_GK_PWD; "
            "[ -f /data/system/gatekeeper.pattern.key ] && echo HAS_GK_PATTERN; "
            "ls -1 /data/system/users/0/spblob /data/system_ce/0/spblob /data/system_de/0/spblob 2>/dev/null | grep -v ':' | grep -v '^$' | wc -l\""
        )
        raw_probe = devices.shell(serial, probe_cmd, timeout_s=30.0)
        for ln in raw_probe.splitlines():
            s = ln.strip()
            if s == "HAS_PWD_KEY":
                has_legacy_pwd = True
            elif s == "HAS_GESTURE_KEY":
                has_legacy_gesture = True
            elif s == "HAS_GK_PWD":
                has_gk_pwd = True
            elif s == "HAS_GK_PATTERN":
                has_gk_pattern = True
            elif s.isdigit():
                spblob_count = int(s)
    except Exception as exc:
        # Was `except Exception: pass`: a failed probe left every flag False, so a
        # device that could not be probed looked like one with no credential
        # files at all.
        acquisitions.record(
            source="/data/system/password.key, gesture.key, gatekeeper.*.key, spblob",
            operation="su probe",
            error=exc,
        )

    has_legacy_key = has_legacy_pwd or has_legacy_gesture
    has_gatekeeper_key = has_gk_pwd or has_gk_pattern

    disabled_val = locksettings_entries.get("lockscreen.disabled")
    is_disabled = disabled_val in ("1", "true", "True")

    # Map lockscreen type
    pwd_type_raw = locksettings_entries.get("lockscreen.password_type")
    lockscreen_type = "UNKNOWN"
    if pwd_type_raw:
        try:
            pwd_type_int = int(pwd_type_raw)
            if pwd_type_int == 0:
                lockscreen_type = "NONE"
            elif pwd_type_int == 65536:
                lockscreen_type = "SWIPE"
            elif pwd_type_int == 131072:
                lockscreen_type = "PATTERN"
            elif pwd_type_int == 262144:
                lockscreen_type = "PIN"
            elif pwd_type_int in (327680, 393216):
                lockscreen_type = "PASSWORD"
        except (ValueError, TypeError):
            pass

    if lockscreen_type == "UNKNOWN":
        if has_legacy_gesture or has_gk_pattern:
            lockscreen_type = "PATTERN"
        elif has_legacy_pwd or has_gk_pwd:
            lockscreen_type = "PIN/PASSWORD"
        elif is_disabled:
            lockscreen_type = "NONE"

    # Determine credential version
    if spblob_count > 0:
        cred_version = "synthetic_password"
    elif has_gatekeeper_key:
        cred_version = "gatekeeper_scrypt"
    elif has_legacy_key:
        cred_version = "legacy_sha1"
    elif is_disabled or lockscreen_type in ("NONE", "SWIPE"):
        cred_version = "none"
    else:
        cred_version = "unknown"

    # Recommendation
    if is_disabled or lockscreen_type in ("NONE", "SWIPE"):
        recommendation = (
            "Lockscreen is disabled or unsecured. Device storage can be imaged/analyzed directly."
        )
    elif cred_version == "legacy_sha1":
        recommendation = (
            "Legacy SHA-1 salt/hash present (/data/system/password.key). "
            "Offline bruteforce supported via recover_pin."
        )
    elif cred_version == "gatekeeper_scrypt":
        recommendation = (
            "Gatekeeper-backed credential detected (/data/system/gatekeeper.*.key). "
            "Offline SHA-1 bruteforce is not applicable; credential is bound to Gatekeeper HAL."
        )
    elif cred_version == "synthetic_password":
        recommendation = (
            "Modern Synthetic Password (spblob) detected (Android 10+). "
            "Credentials are protected by TEE/StrongBox hardware keys. "
            "Offline bruteforce is not applicable."
        )
    else:
        recommendation = (
            "Lockscreen configuration is present but credential mechanism could not be determined."
        )

    if acquisitions.failed:
        # The recommendation is derived from flags that defaulted to False when a
        # read failed, so it must say so rather than read as a finding.
        recommendation = (
            f"{recommendation} INCOMPLETE: {acquisitions.summary()} "
            f"({'; '.join(acquisitions.sources())}). Treat the state above as unverified "
            "and re-run with root access before relying on it."
        )

    found = bool(locksettings_entries) or has_legacy_key or has_gatekeeper_key or spblob_count > 0

    return LockscreenSecurityAudit(
        serial=serial,
        lockscreen_type=lockscreen_type,
        is_disabled=is_disabled,
        credential_version=cred_version,
        has_legacy_key=has_legacy_key,
        has_gatekeeper_key=has_gatekeeper_key,
        spblob_count=spblob_count,
        locksettings_entries=locksettings_entries,
        recommendation=recommendation,
        status=acquisitions.status(found=found),
        acquisition_errors=acquisitions.as_dicts(),
    )


def recover_pin(devices: DeviceManager, serial: str, length: int) -> str:
    if length <= 0 or length > 12:
        raise DeviceError("length must be between 1 and 12")
    if not devices.has_root(serial):
        raise DeviceError("Root required to access lock credentials data")

    try:
        pass
    except Exception as e:
        raise DeviceError("dfs_core extension is not available") from e

    with secure_temp_dir(prefix="dfs-pin-") as d:
        return export_pin_recovery(devices, serial, length, d).pin


def export_pin_recovery(
    devices: DeviceManager, serial: str, length: int, output_dir: pathlib.Path
) -> PinRecovery:
    if length <= 0 or length > 12:
        raise DeviceError("length must be between 1 and 12")
    if not devices.has_root(serial):
        raise DeviceError("Root required to access lock credentials data")

    try:
        import dfs.dfs_core as dfs_core
    except Exception as exc:
        raise DeviceError("dfs_core extension is not available") from exc

    output_dir.mkdir(parents=True, exist_ok=True)
    db_path = pull_locksettings_db(devices, serial, output_dir)
    key_path = pull_password_key(devices, serial, output_dir)
    salt = _extract_salt_from_locksettings_db(db_path)
    sha1_hex = _extract_sha1_from_password_key(key_path)
    if salt is None or sha1_hex is None:
        raise PinDataNotFound(
            "Unable to locate legacy salt/hash for PIN recovery. "
            "This device may use Gatekeeper or Synthetic Password (spblob). "
            "Run audit_lockscreen_security to inspect the lockscreen architecture."
        )

    pin = dfs_core.bruteforce_android_pin_sha1(sha1_hex, int(salt), int(length))
    if pin is None:
        raise PinDataNotFound("PIN not found")
    return PinRecovery(
        serial=serial,
        length=length,
        pin=pin,
        salt=int(salt),
        password_key_sha1=sha1_hex,
        locksettings_db_path=db_path,
        password_key_path=key_path,
    )
