from __future__ import annotations

import dataclasses
import pathlib

from dfs.core.device import DeviceManager
from dfs.core.exceptions import DeviceError
from dfs.core.logging import get_logger
from dfs.core.security import secure_temp_dir
from dfs.modules.credentials._wifi_parse import (
    parse_softap_conf,
    parse_wifi_config_store_xml,
    parse_wpa_supplicant,
)

log = get_logger()


@dataclasses.dataclass(frozen=True)
class WifiCredential:
    """Saved WiFi network credential extracted from the device."""

    ssid: str
    psk: str | None
    security: str | None = None


@dataclasses.dataclass(frozen=True)
class WifiExtraction:
    serial: str
    source_remote_path: str
    source_local_path: pathlib.Path
    credentials: list[WifiCredential]
    candidate_paths: list[str]


def _parse_wpa_supplicant(text: str) -> list[WifiCredential]:
    return [
        WifiCredential(ssid=ssid, psk=psk, security=security)
        for ssid, psk, security in parse_wpa_supplicant(text)
    ]


def _parse_wifi_config_store_xml(path: pathlib.Path) -> list[WifiCredential]:
    return [
        WifiCredential(ssid=ssid, psk=psk, security=security)
        for ssid, psk, security in parse_wifi_config_store_xml(path)
    ]


def export_wifi_credentials(
    devices: DeviceManager, serial: str, output_dir: pathlib.Path
) -> WifiExtraction:
    if not devices.has_root(serial):
        raise DeviceError("Root required to access WiFi configs")
    output_dir.mkdir(parents=True, exist_ok=True)
    candidates = [
        "/data/misc/apexdata/com.android.wifi/WifiConfigStore.xml",
        "/data/misc/wifi/WifiConfigStore.xml",
        "/data/misc/wifi/softap.conf",
        "/data/misc/wifi/wpa_supplicant.conf",
        "/data/wifi/bcm_supp.conf",
    ]
    for remote in candidates:
        local = output_dir / pathlib.Path(remote).name
        try:
            devices.pull(serial, remote, local, timeout_s=60.0)
        except Exception:
            log.debug("wifi_pull_failed", exc_info=True, serial=serial, remote_path=remote)
            continue
        if not local.exists() or local.stat().st_size == 0:
            continue
        try:
            if local.suffix.lower() == ".xml":
                rows = _parse_wifi_config_store_xml(local)
            elif local.name == "softap.conf":
                rows = [
                    WifiCredential(ssid=ssid, psk=psk, security=security)
                    for ssid, psk, security in parse_softap_conf(
                        local.read_text(encoding="utf-8", errors="ignore")
                    )
                ]
            else:
                rows = _parse_wpa_supplicant(local.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            log.debug("wifi_parse_failed", exc_info=True, serial=serial, local_path=str(local))
            continue
        if not rows:
            continue
        return WifiExtraction(
            serial=serial,
            source_remote_path=remote,
            source_local_path=local,
            credentials=rows,
            candidate_paths=candidates,
        )
    raise DeviceError("No supported WiFi config file found")


def extract_wifi_passwords(devices: DeviceManager, serial: str) -> list[WifiCredential]:
    """Extract saved WiFi SSIDs and PSKs from a rooted Android device."""
    with secure_temp_dir(prefix="dfs-wifi-") as d:
        return export_wifi_credentials(devices, serial, d).credentials


def format_wifi_qr_code(cred: WifiCredential) -> str:
    """Format credential as a standard WiFi QR code URI (MECARD schema).

    Format: WIFI:S:<ssid>;T:<security>;P:<password>;;
    """
    sec = cred.security or ("WPA" if cred.psk else "nopass")
    sec_upper = sec.upper()
    if "WPA" in sec_upper or "SAE" in sec_upper:
        sec_type = "WPA"
    elif "WEP" in sec_upper:
        sec_type = "WEP"
    elif not cred.psk or sec_upper in ("NONE", "NOPASS"):
        sec_type = "nopass"
    else:
        sec_type = "WPA"

    def _esc(s: str) -> str:
        return (
            s.replace("\\", "\\\\")
            .replace(";", "\\;")
            .replace(",", "\\,")
            .replace(":", "\\:")
            .replace('"', '\\"')
        )

    psk_part = f"P:{_esc(cred.psk)};" if cred.psk else ""
    return f"WIFI:S:{_esc(cred.ssid)};T:{sec_type};{psk_part};"
