from __future__ import annotations

import os
import pathlib
import re
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager

from dfs.core.cleanup import register_temp_path, unregister_temp_path
from dfs.core.device import DeviceManager
from dfs.core.exceptions import DeviceError
from dfs.core.logging import get_logger

log = get_logger()
_RE_ANDROID_PKG = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+$")


def _sh_quote(value: str) -> str:
    return "'" + value.replace("'", "'\"'\"'") + "'"


def validate_android_package_name(package_name: str) -> str:
    candidate = package_name.strip()
    if not _RE_ANDROID_PKG.match(candidate):
        raise DeviceError("Invalid Android package name")
    return candidate


def resolve_remote_apk(
    devices: DeviceManager, serial: str, package_name: str, *, timeout_s: float = 20.0
) -> str:
    """Return the on-device path of an installed APK, preferring base.apk."""
    out = devices.shell(serial, f"pm path {package_name}", timeout_s=timeout_s)
    apk_paths = []
    for ln in out.splitlines():
        s = ln.strip()
        if s.startswith("package:"):
            apk_paths.append(s.split("package:", 1)[1].strip())
    if not apk_paths:
        raise DeviceError("Unable to locate APK path via pm")
    for candidate in apk_paths:
        if candidate.endswith("/base.apk"):
            return candidate
    return apk_paths[0]


def pull_apk_from_device(
    devices: DeviceManager, serial: str, package_name: str, *, timeout_s: float = 180.0
) -> pathlib.Path:
    """Pull an installed APK, preferring a direct transfer over root staging.

    Modern Android exposes installed APKs as world-readable, so a plain pull
    works on unrooted devices. The su + /sdcard staging route is kept as a
    fallback for builds where the base APK is not directly readable.
    """
    package_name = validate_android_package_name(package_name)
    remote_apk = resolve_remote_apk(devices, serial, package_name)
    local = _temporary_apk_path()
    direct_error: Exception | None = None
    try:
        devices.pull(serial, remote_apk, local, timeout_s=timeout_s)
        _ensure_readable(local)
    except Exception as exc:
        direct_error = exc
        log.debug("apk_direct_pull_failed", exc_info=True, serial=serial, remote=remote_apk)
    else:
        return local

    if not devices.has_root(serial):
        discard_pulled_apk(local)
        message = (
            "Unable to pull APK directly and no root available to stage it from "
            f"/data/app: {direct_error or 'unknown error'}"
        )
        if isinstance(direct_error, ApkReadBlockedError):
            raise ApkReadBlockedError(message) from direct_error
        raise DeviceError(message)
    return _pull_via_root_staging(
        devices, serial, package_name, remote_apk, local, timeout_s=timeout_s
    )


def _ensure_readable(path: pathlib.Path) -> None:
    """Fail loudly when the pulled copy cannot be read back.

    Antivirus software (and occasionally ACLs) can block reads of a pulled APK,
    which otherwise surfaces much later as an opaque error inside the APK
    parser.
    """
    if not path.exists() or path.stat().st_size == 0:
        raise ApkReadBlockedError("Pulled APK is empty")
    try:
        with path.open("rb") as handle:
            if not handle.read(4):
                raise ApkReadBlockedError("Pulled APK is empty")
    except OSError as exc:
        raise ApkReadBlockedError(
            f"Pulled APK is not readable ({exc}); antivirus or file permissions may be blocking it"
        ) from exc


class ApkReadBlockedError(DeviceError):
    """Raised when the pulled APK exists but cannot be read back."""


def discard_pulled_apk(path: pathlib.Path) -> None:
    """Delete a pulled APK copy and stop tracking it for exit cleanup."""
    unregister_temp_path(path)
    path.unlink(missing_ok=True)


@contextmanager
def pulled_apk(
    devices: DeviceManager, serial: str, package_name: str, *, timeout_s: float = 180.0
) -> Iterator[pathlib.Path]:
    """Yield a temporary on-device APK copy, always removing it afterwards."""
    path = pull_apk_from_device(devices, serial, package_name, timeout_s=timeout_s)
    try:
        yield path
    finally:
        discard_pulled_apk(path)


def _temporary_apk_path() -> pathlib.Path:
    handle = tempfile.NamedTemporaryFile(prefix="dfs-apkpull-", suffix=".apk", delete=False)
    os.chmod(handle.name, 0o600)
    handle.close()
    path = pathlib.Path(handle.name)
    # Tracked so an interrupted run is still swept by cleanup_all().
    register_temp_path(path)
    return path


def _pull_via_root_staging(
    devices: DeviceManager,
    serial: str,
    package_name: str,
    remote_apk: str,
    local: pathlib.Path,
    *,
    timeout_s: float,
) -> pathlib.Path:
    tmp_remote = f"/sdcard/dfs-{package_name}-{int(time.time())}.apk"
    devices.shell(
        serial,
        f'su -c "cp {_sh_quote(remote_apk)} {_sh_quote(tmp_remote)} 2>/dev/null"',
        timeout_s=60.0,
    )
    try:
        devices.pull(serial, tmp_remote, local, timeout_s=timeout_s)
        _ensure_readable(local)
        return local
    finally:
        try:
            devices.shell(
                serial, f'su -c "rm -f {_sh_quote(tmp_remote)} 2>/dev/null"', timeout_s=10.0
            )
        except Exception:
            log.warning("apk_pull_cleanup_failed", exc_info=True, serial=serial, remote=tmp_remote)
