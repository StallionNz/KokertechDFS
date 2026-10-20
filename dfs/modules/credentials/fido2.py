from __future__ import annotations

import dataclasses
import pathlib

from dfs.core.acquisition import AcquisitionLog, AcquisitionStatus
from dfs.core.device import DeviceManager
from dfs.core.exceptions import DeviceError
from dfs.core.logging import get_logger
from dfs.core.security import secure_temp_dir
from dfs.modules.credentials._passkey_exports import (
    TARGETED_PASSKEY_PATHS,
    PasskeyRecord,
    parse_passkeys_from_sqlite,
    safe_passkey_filename,
    sh_quote,
)

log = get_logger()

__all__ = [
    "TARGETED_PASSKEY_PATHS",
    "PasskeyArtifact",
    "PasskeyRecord",
    "find_passkey_artifacts",
    "parse_passkeys_from_sqlite",
    "pull_passkey_artifacts",
]


@dataclasses.dataclass(frozen=True)
class PasskeyArtifact:
    remote_path: str
    local_path: str | None
    size: int | None
    #: Whether the record parse actually read this artifact, and what it could not
    #: read. Required, with no default: an artifact that carries no records because
    #: the pull or the parse failed is not the same as one that has none, and a
    #: caller has to say which it is holding.
    status: AcquisitionStatus
    acquisition_errors: list[dict[str, str]]
    records: list[PasskeyRecord] = dataclasses.field(default_factory=list)


def find_passkey_artifacts(devices: DeviceManager, serial: str, *, limit: int = 200) -> list[str]:
    if not devices.has_root(serial):
        raise DeviceError("Root required to locate passkey artifacts in /data")

    found_paths: list[str] = []
    seen: set[str] = set()

    # 1. First probe targeted well-known passkey & credential DB locations
    try:
        check_script = (
            "for p in "
            + " ".join(sh_quote(p) for p in TARGETED_PASSKEY_PATHS)
            + '; do [ -f "$p" ] && echo "$p"; done'
        )
        raw_targeted = devices.shell(serial, f'su -c "{check_script}"', timeout_s=30.0)
        for ln in raw_targeted.splitlines():
            p = ln.strip()
            if p and p not in seen:
                seen.add(p)
                found_paths.append(p)
                if len(found_paths) >= limit:
                    return found_paths
    except Exception:
        log.warning("targeted_passkey_check_failed", exc_info=True, serial=serial)

    # 2. Broader discovery in /data
    remaining = max(1, limit - len(found_paths))
    cmd = (
        'su -c "find /data -maxdepth 5 -type f '
        "\\( -iname '*fido*' -o -iname '*passkey*' -o -iname '*credential*' -o -iname '*webauthn*' \\) "
        "2>/dev/null | head -n " + str(int(remaining)) + '"'
    )
    raw = devices.shell(serial, cmd, timeout_s=60.0)
    for ln in raw.splitlines():
        p = ln.strip()
        if p and p not in seen:
            seen.add(p)
            found_paths.append(p)
            if len(found_paths) >= limit:
                break

    return found_paths


def pull_passkey_artifacts(
    devices: DeviceManager,
    serial: str,
    *,
    output_dir: pathlib.Path,
    limit: int = 200,
) -> list[PasskeyArtifact]:
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = find_passkey_artifacts(devices, serial, limit=limit)
    out: list[PasskeyArtifact] = []
    with secure_temp_dir(prefix="dfs-passkeys-") as d:
        for rp in paths:
            name = safe_passkey_filename(rp)
            tmp_remote = f"/sdcard/dfs-{name}"
            local_tmp = d / name
            try:
                devices.shell(
                    serial,
                    f'su -c "cp {sh_quote(rp)} {sh_quote(tmp_remote)} 2>/dev/null"',
                    timeout_s=30.0,
                )
                devices.pull(serial, tmp_remote, local_tmp, timeout_s=120.0)
                try:
                    devices.shell(
                        serial, f'su -c "rm -f {sh_quote(tmp_remote)} 2>/dev/null"', timeout_s=10.0
                    )
                except Exception:
                    log.warning(
                        "passkey_cleanup_failed", exc_info=True, serial=serial, remote=tmp_remote
                    )
                final = output_dir / local_tmp.name
                final.write_bytes(local_tmp.read_bytes())

                # Attempt SQLite extraction for WebAuthn / Passkey tables
                acquisitions = AcquisitionLog(subject="passkey_parse")
                records: list[PasskeyRecord] = []
                try:
                    records = parse_passkeys_from_sqlite(final, log=acquisitions)
                except Exception as exc:
                    acquisitions.record(source=str(final), operation="parse passkeys", error=exc)
                    log.warning("passkey_parse_failed", exc_info=True, local_path=str(final))

                out.append(
                    PasskeyArtifact(
                        remote_path=rp,
                        local_path=str(final),
                        size=final.stat().st_size,
                        records=records,
                        status=acquisitions.status(found=bool(records)),
                        acquisition_errors=acquisitions.as_dicts(),
                    )
                )
            except Exception as exc:
                log.warning("passkey_pull_failed", exc_info=True, serial=serial, remote=rp)
                # The artifact is reported with no records because the pull failed.
                # Recording that is the difference between "no passkeys here" and
                # "we never got this file".
                pull_log = AcquisitionLog(subject="passkey_pull")
                pull_log.record(source=rp, operation="pull artifact", error=exc)
                out.append(
                    PasskeyArtifact(
                        remote_path=rp,
                        local_path=None,
                        size=None,
                        records=[],
                        status=pull_log.status(found=False),
                        acquisition_errors=pull_log.as_dicts(),
                    )
                )
    return out
