"""TCP, directory, and backup operations extracted from AdbClient.

These methods handle network connection management, directory transfer,
and backup/restore workflows. They depend on ``self.run()`` from the
core ADB client.
"""

from __future__ import annotations

import pathlib
import re
from typing import Any

from dfs.core.exceptions import DeviceError, ExternalToolError


class AdbOperationMixin:
    """Mixin providing TCP, directory, and backup methods for AdbClient."""

    # These are provided by AdbClient at runtime:
    _log: Any
    run: Any

    def disconnect(self, host: str, timeout_s: float = 10.0) -> str:
        """Disconnect from a TCP/IP device."""
        self._log.info("adb_disconnect", host=host)
        return self.run(["disconnect", host], timeout_s=timeout_s).strip()

    def tcp_port(self, serial: str, port: int = 5555, timeout_s: float = 10.0) -> str:
        """Restart ADB daemon on device with TCP on specified port."""
        if not serial:
            raise DeviceError("Missing device serial")
        self._log.info("adb_tcp_port", serial=serial, port=port)
        return self.run(["-s", serial, "tcpip", str(port)], timeout_s=timeout_s).strip()

    def is_tcp_device(self, serial: str) -> bool:
        """Check if a device serial is a TCP/IP endpoint."""
        ip_port_pattern = r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}:\d+$"
        return bool(re.match(ip_port_pattern, serial))

    def pull_directory(
        self,
        serial: str,
        remote_dir: str,
        local_dir: pathlib.Path,
        timeout_s: float = 600.0,
    ) -> bool:
        """Pull a directory from the device."""
        if not serial:
            raise DeviceError("Missing device serial")
        local_dir.mkdir(parents=True, exist_ok=True)
        try:
            self._log.info(
                "adb_pull_directory", serial=serial, remote=remote_dir, local=str(local_dir)
            )
            self.run(["-s", serial, "pull", remote_dir, str(local_dir)], timeout_s=timeout_s)
            return True
        except ExternalToolError:
            return False

    def push_directory(
        self,
        serial: str,
        local_dir: pathlib.Path,
        remote_dir: str,
        timeout_s: float = 600.0,
    ) -> bool:
        """Push a directory to the device."""
        if not serial:
            raise DeviceError("Missing device serial")
        if not local_dir.exists():
            raise DeviceError(f"Local directory does not exist: {local_dir}")
        try:
            self._log.info(
                "adb_push_directory", serial=serial, local=str(local_dir), remote=remote_dir
            )
            self.run(["-s", serial, "push", str(local_dir), remote_dir], timeout_s=timeout_s)
            return True
        except ExternalToolError:
            return False

    def backup(
        self,
        serial: str,
        output_path: pathlib.Path,
        packages: list[str] | None = None,
        include_apk: bool = True,
        include_shared: bool = True,
        timeout_s: float = 600.0,
    ) -> bool:
        """Create an ADB backup."""
        if not serial:
            raise DeviceError("Missing device serial")
        args = ["-s", serial, "backup", "-f", str(output_path)]
        if include_apk:
            args.append("-apk")
        if include_shared:
            args.append("-shared")
        if packages:
            args.extend(packages)
        else:
            args.append("-all")
        self._log.info("adb_backup", serial=serial, output=str(output_path))
        try:
            self.run(args, timeout_s=timeout_s)
            return output_path.exists()
        except ExternalToolError:
            return output_path.exists()

    def restore(self, serial: str, backup_path: pathlib.Path, timeout_s: float = 600.0) -> str:
        """Restore an ADB backup."""
        if not serial:
            raise DeviceError("Missing device serial")
        if not backup_path.exists():
            raise DeviceError(f"Backup file does not exist: {backup_path}")
        self._log.info("adb_restore", serial=serial, backup=str(backup_path))
        return self.run(["-s", serial, "restore", str(backup_path)], timeout_s=timeout_s).strip()
