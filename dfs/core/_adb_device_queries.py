"""Device query methods extracted from AdbClient.

These methods handle device information, root detection, authorization
checks, and package management. They depend on ``self.run()`` and
``self.shell()`` from the core ADB client.
"""

from __future__ import annotations

import contextlib
import re
from typing import Any

from dfs.core.exceptions import DeviceError, ExternalToolError


class AdbDeviceQueryMixin:
    """Mixin providing device query methods for AdbClient."""

    # These are provided by AdbClient at runtime:
    _log: Any
    run: Any
    shell: Any
    list_devices: Any

    def has_su(self, serial: str) -> bool:
        """Return True if ``su`` exists on the device."""
        self._log.debug("adb_has_su", serial=serial)
        out = self.shell(serial, "command -v su >/dev/null 2>&1; echo $?", timeout_s=10.0)
        return out.strip().endswith("0")

    def getprop(self, serial: str) -> dict[str, str]:
        """Return Android system properties via ``getprop``."""
        self._log.debug("adb_getprop", serial=serial)
        raw = self.shell(serial, "getprop", timeout_s=15.0)
        props: dict[str, str] = {}
        pattern = re.compile(r"^\[(?P<k>.+?)\]: \[(?P<v>.*)\]$")
        for line in raw.splitlines():
            m = pattern.match(line.strip())
            if not m:
                continue
            props[m.group("k")] = m.group("v")
        return props

    def check_adb_auth(self, serial: str, timeout_s: float = 10.0) -> dict[str, Any]:
        """Check if ADB requires authorization."""
        result: dict[str, Any] = {
            "authorized": False,
            "unauthorized": False,
            "offline": False,
            "error": None,
        }
        try:
            devices = self.list_devices()
            for dev in devices:
                if dev.serial == serial:
                    if dev.state == "device":
                        result["authorized"] = True
                    elif dev.state == "unauthorized":
                        result["unauthorized"] = True
                    elif dev.state == "offline":
                        result["offline"] = True
                    break
            if result["authorized"]:
                try:
                    self.shell(serial, "echo test", timeout_s=timeout_s)
                    result["shell_access"] = True
                except ExternalToolError:
                    result["shell_access"] = False
        except Exception as e:
            result["error"] = str(e)
        return result

    def check_root(self, serial: str, timeout_s: float = 10.0) -> dict[str, Any]:
        """Check for root access on device."""
        result: dict[str, Any] = {
            "has_su": False,
            "has_root": False,
            "has_adb_root": False,
            "error": None,
        }
        try:
            result["has_su"] = self.has_su(serial)
            user = self.shell(serial, "id", timeout_s=timeout_s).strip()
            result["current_user"] = user
            if "uid=0" in user or "root" in user:
                result["has_root"] = True
            try:
                root_out = self.run(["-s", serial, "root"], timeout_s=timeout_s)
                if (
                    "restarting adbd as root" in root_out.lower()
                    or "already running as root" in root_out.lower()
                ):
                    result["has_adb_root"] = True
            except ExternalToolError:
                pass
        except Exception as e:
            result["error"] = str(e)
        return result

    def get_device_info(self, serial: str, timeout_s: float = 30.0) -> dict[str, Any]:
        """Get comprehensive device information."""
        info: dict[str, Any] = {}
        try:
            props = self.getprop(serial)
            info["android_version"] = props.get("ro.build.version.release", "Unknown")
            info["sdk_version"] = props.get("ro.build.version.sdk", "Unknown")
            info["build_fingerprint"] = props.get("ro.build.fingerprint", "Unknown")
            info["model"] = props.get("ro.product.model", "Unknown")
            info["manufacturer"] = props.get("ro.product.manufacturer", "Unknown")
            info["device"] = props.get("ro.product.device", "Unknown")
            info["product"] = props.get("ro.product.name", "Unknown")
            info["brand"] = props.get("ro.product.brand", "Unknown")
            info["security_patch"] = props.get("ro.build.version.security_patch", "Unknown")
            info["is_secure"] = props.get("ro.secure", "1") == "1"
            info["is_debuggable"] = props.get("ro.debuggable", "0") == "1"
            info["build_type"] = props.get("ro.build.type", "Unknown")
            info["build_tags"] = props.get("ro.build.tags", "Unknown")
            info["current_user"] = self.shell(serial, "id", timeout_s=timeout_s).strip()
            root_info = self.check_root(serial, timeout_s)
            info["has_root"] = root_info.get("has_root", False)
            info["has_su"] = root_info.get("has_su", False)
            try:
                ip_info = self.shell(
                    serial, "ip addr show wlan0 2>/dev/null | grep 'inet '", timeout_s=timeout_s
                )
                if ip_info:
                    match = re.search(r"inet (\d+\.\d+\.\d+\.\d+)", ip_info)
                    if match:
                        info["ip_address"] = match.group(1)
            except Exception:
                self._log.debug("adb_ip_lookup_failed", serial=serial)
        except Exception as e:
            info["error"] = str(e)
        return info

    def list_packages(
        self, serial: str, filter_type: str = "all", timeout_s: float = 60.0
    ) -> list[str]:
        """List installed packages on device."""
        if not serial:
            raise DeviceError("Missing device serial")
        args = ["-s", serial, "shell", "pm", "list", "packages"]
        if filter_type == "third-party":
            args.append("-3")
        elif filter_type == "system":
            args.append("-s")
        elif filter_type == "enabled":
            args.append("-e")
        elif filter_type == "disabled":
            args.append("-d")
        self._log.debug("adb_list_packages", serial=serial, filter=filter_type)
        output = self.run(args, timeout_s=timeout_s)
        packages: list[str] = []
        for line in output.splitlines():
            line = line.strip()
            if line.startswith("package:"):
                packages.append(line[8:])
        return packages

    def get_package_info(
        self, serial: str, package_name: str, timeout_s: float = 30.0
    ) -> dict[str, Any]:
        """Get detailed package information."""
        if not serial:
            raise DeviceError("Missing device serial")
        info: dict[str, Any] = {"package_name": package_name}
        try:
            output = self.shell(serial, f"dumpsys package {package_name}", timeout_s=timeout_s)
            for line in output.splitlines():
                line = line.strip()
                if line.startswith("versionName="):
                    info["version_name"] = line.split("=")[1]
                elif line.startswith("versionCode="):
                    with contextlib.suppress(ValueError):
                        info["version_code"] = int(line.split("=")[1])
                elif "dataDir=" in line:
                    info["data_dir"] = line.split("dataDir=")[1].split()[0]
                elif "sourceDir=" in line:
                    info["apk_path"] = line.split("sourceDir=")[1].split()[0]
                elif "primaryCpuAbi=" in line:
                    info["abi"] = line.split("primaryCpuAbi=")[1].split()[0]
                elif "targetSdk=" in line:
                    with contextlib.suppress(ValueError, IndexError):
                        info["target_sdk"] = int(line.split("targetSdk=")[1].split()[0])
            if "debuggable" in output.lower():
                info["is_debuggable"] = True
        except Exception as e:
            info["error"] = str(e)
        return info
