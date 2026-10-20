from __future__ import annotations

import asyncio
import dataclasses
import pathlib
import subprocess  # nosec B404 - subprocess is essential for ADB CLI interaction; all calls use controlled arguments
import time
from collections.abc import Sequence

from dfs.core._adb_device_queries import AdbDeviceQueryMixin
from dfs.core._adb_operations import AdbOperationMixin
from dfs.core.console import NO_CONSOLE_FLAG
from dfs.core.exceptions import DeviceError, ExternalToolError, RateLimitExceeded
from dfs.core.execution_policy import ExecutionGateway, ExecutionIntent
from dfs.core.logging import get_logger
from dfs.core.rate_limiter import RateLimiter

#: Rate-limit key for operations with no `-s <serial>` (e.g. `adb devices`,
#: `adb connect`). Such calls still pass through the limiter, on one shared
#: bucket, rather than bypassing it.
_NO_DEVICE_KEY = "<no-device>"


@dataclasses.dataclass(frozen=True)
class AdbDevice:
    """Represents a single `adb devices -l` entry."""

    serial: str
    state: str
    model: str | None = None
    device: str | None = None
    transport_id: str | None = None


class _RateLimitedMixin:
    """The single ADB rate-limit gate, shared by the sync and async clients.

    `dfs/core/rate_limiter.py` was implemented, tested, config-exposed and
    documented while nothing called it: `rate_limit_per_device` and
    `rate_limit_global` had no effect (scan finding F-3). Every adb invocation now
    passes through here, so no operation can bypass the throttle by not going
    through one particular client.
    """

    _rate_limiter: RateLimiter | None = None

    def _rate_limit_key(self, args: Sequence[str]) -> str:
        """Return the per-device throttle key for an adb invocation.

        The serial is the value after `-s`, which every per-device mixin method
        already passes. Calls with no target share one bucket rather than
        escaping the limiter.
        """
        argv = list(args)
        try:
            index = argv.index("-s")
        except ValueError:
            return _NO_DEVICE_KEY
        if index + 1 < len(argv):
            return str(argv[index + 1])
        return _NO_DEVICE_KEY

    def _acquire_rate_limit(self, args: Sequence[str]) -> None:
        """Wait for a rate-limit token, or refuse the operation outright.

        Raising is deliberate: an operation that never ran must not be
        indistinguishable from one that did.
        """
        if self._rate_limiter is None:
            return
        serial = self._rate_limit_key(args)
        if not self._rate_limiter.acquire(serial):
            raise RateLimitExceeded(
                f"rate limit exceeded for device {serial}; "
                f"per-device={self._rate_limiter.per_device_limit}/s, "
                f"global={self._rate_limiter.global_limit}/s "
                "(raise rate_limit_per_device / rate_limit_global to allow more)"
            )

    async def _acquire_rate_limit_async(self, args: Sequence[str]) -> None:
        """Acquire off the event loop so a throttle cannot stall the CLI/TUI."""
        if self._rate_limiter is None:
            return
        await asyncio.to_thread(self._acquire_rate_limit, args)


class AdbClient(_RateLimitedMixin, AdbDeviceQueryMixin, AdbOperationMixin):
    """Type-safe wrapper around the `adb` CLI."""

    def __init__(
        self,
        adb_path: str = "adb",
        *,
        execution_gateway: ExecutionGateway | None = None,
        execution_intent: ExecutionIntent | None = None,
        rate_limiter: RateLimiter | None = None,
    ) -> None:
        """Create a new client.

        Args:
            adb_path: Path to the adb binary.
            execution_gateway: Optional gateway used instead of spawning adb.
            execution_intent: Default execution intent for this client.
            rate_limiter: Optional throttle applied to every adb invocation. When
                omitted, calls are unthrottled (matching the previous behaviour).
        """
        self._adb_path = adb_path
        self._execution_gateway = execution_gateway
        self._execution_intent = execution_intent
        self._rate_limiter = rate_limiter
        self._log = get_logger()

    @property
    def adb_path(self) -> str:
        """Return the adb binary path."""
        return self._adb_path

    def run(
        self,
        args: Sequence[str],
        timeout_s: float = 30.0,
        *,
        execution_intent: ExecutionIntent | None = None,
        execution_gateway: ExecutionGateway | None = None,
    ) -> str:
        """Run an adb command and return stdout.

        Args:
            args: adb arguments, excluding the adb binary itself.
            timeout_s: Maximum runtime.

        Returns:
            Command stdout.

        Raises:
            ExternalToolError: If adb is missing, times out, or returns non-zero.
            RateLimitExceeded: If the configured rate limit refuses the operation.
        """
        self._acquire_rate_limit(args)
        start = time.perf_counter()
        self._log.debug(
            "adb_run_start", adb_path=self._adb_path, args=list(args), timeout_s=timeout_s
        )
        try:
            intent = execution_intent or self._execution_intent
            if intent is not None:
                gateway = execution_gateway or self._execution_gateway or ExecutionGateway()
                result = gateway.run_adb(
                    intent,
                    args,
                    adb_path=self._adb_path,
                    timeout_s=timeout_s,
                )
                if result.return_code != 0:
                    msg = (
                        result.stderr.strip()
                        or result.stdout.strip()
                        or f"adb failed: {list(args)}"
                    )
                    raise ExternalToolError(msg)
                return result.stdout
            proc = subprocess.run(  # nosec B603 - shell=False and list of arguments prevents shell injection
                [self._adb_path, *args],
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_s,
                creationflags=NO_CONSOLE_FLAG,
            )
        except FileNotFoundError as e:
            self._log.error(
                "adb_run_missing", adb_path=self._adb_path, args=list(args), exc_info=True
            )
            raise ExternalToolError(f"adb not found: {self._adb_path}") from e
        except subprocess.TimeoutExpired as e:
            self._log.error(
                "adb_run_timeout",
                adb_path=self._adb_path,
                args=list(args),
                timeout_s=timeout_s,
                exc_info=True,
            )
            raise ExternalToolError(f"adb timed out: {args}") from e

        if proc.returncode != 0:
            msg = proc.stderr.strip() or proc.stdout.strip() or f"adb failed: {args}"
            self._log.error(
                "adb_run_failed",
                adb_path=self._adb_path,
                args=list(args),
                rc=proc.returncode,
                elapsed_s=round(time.perf_counter() - start, 6),
                stderr=(proc.stderr.strip()[:400] if proc.stderr else ""),
                stdout=(proc.stdout.strip()[:400] if proc.stdout else ""),
            )
            raise ExternalToolError(msg)
        self._log.debug(
            "adb_run_ok",
            adb_path=self._adb_path,
            args=list(args),
            elapsed_s=round(time.perf_counter() - start, 6),
        )
        return proc.stdout

    def list_devices(self) -> list[AdbDevice]:
        """List devices visible to adb."""
        out = self.run(["devices", "-l"])
        lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
        devices: list[AdbDevice] = []
        for ln in lines[1:]:
            if ln.startswith("*"):
                continue
            parts = ln.split()
            if len(parts) < 2:
                continue
            serial, state = parts[0], parts[1]
            kv = {}
            for p in parts[2:]:
                if ":" not in p:
                    continue
                k, v = p.split(":", 1)
                kv[k] = v
            devices.append(
                AdbDevice(
                    serial=serial,
                    state=state,
                    model=kv.get("model"),
                    device=kv.get("device"),
                    transport_id=kv.get("transport_id"),
                )
            )
        return devices

    def connect(self, host: str, timeout_s: float = 10.0) -> str:
        """Connect to a TCP/IP device.

        Args:
            host: Host:port endpoint.
            timeout_s: Maximum runtime.
        """
        self._log.info("adb_connect", host=host, timeout_s=timeout_s)
        return self.run(["connect", host], timeout_s=timeout_s).strip()

    def shell(
        self,
        serial: str,
        command: str,
        timeout_s: float = 30.0,
        *,
        execution_intent: ExecutionIntent | None = None,
        execution_gateway: ExecutionGateway | None = None,
    ) -> str:
        """Run `adb shell` on a device and return stdout.

        Args:
            serial: Device serial.
            command: Shell command.
            timeout_s: Maximum runtime.

        Raises:
            DeviceError: If serial is missing.
            ExternalToolError: If adb fails.
        """
        if not serial:
            raise DeviceError("Missing device serial")
        self._log.debug(
            "adb_shell",
            serial=serial,
            command=(command[:256] + "…" if len(command) > 256 else command),
            timeout_s=timeout_s,
        )
        return self.run(
            ["-s", serial, "shell", command],
            timeout_s=timeout_s,
            execution_intent=execution_intent,
            execution_gateway=execution_gateway,
        )

    def pull(
        self, serial: str, remote_path: str, local_path: pathlib.Path, timeout_s: float = 120.0
    ) -> None:
        """Pull a file from the device.

        Args:
            serial: Device serial.
            remote_path: Path on the device.
            local_path: Destination path.
            timeout_s: Maximum runtime.
        """
        if not serial:
            raise DeviceError("Missing device serial")
        local_path.parent.mkdir(parents=True, exist_ok=True)
        self._log.debug(
            "adb_pull",
            serial=serial,
            remote_path=remote_path,
            local_path=str(local_path),
            timeout_s=timeout_s,
        )
        self.run(["-s", serial, "pull", remote_path, str(local_path)], timeout_s=timeout_s)

    def push(
        self, serial: str, local_path: pathlib.Path, remote_path: str, timeout_s: float = 120.0
    ) -> None:
        """Push a file to the device.

        Args:
            serial: Device serial.
            local_path: Source path.
            remote_path: Destination path on the device.
            timeout_s: Maximum runtime.
        """
        if not serial:
            raise DeviceError("Missing device serial")
        if not local_path.exists():
            raise DeviceError(f"Local path does not exist: {local_path}")
        self._log.debug(
            "adb_push",
            serial=serial,
            local_path=str(local_path),
            remote_path=remote_path,
            timeout_s=timeout_s,
        )
        self.run(["-s", serial, "push", str(local_path), remote_path], timeout_s=timeout_s)

    def install(
        self, serial: str, apk_path: pathlib.Path, replace: bool = True, timeout_s: float = 300.0
    ) -> str:
        """Install an APK on the device."""
        if not serial:
            raise DeviceError("Missing device serial")
        if not apk_path.exists():
            raise DeviceError(f"APK does not exist: {apk_path}")
        args = ["-s", serial, "install"]
        if replace:
            args.append("-r")
        args.append(str(apk_path))
        self._log.info(
            "adb_install",
            serial=serial,
            apk_path=str(apk_path),
            replace=replace,
            timeout_s=timeout_s,
        )
        return self.run(args, timeout_s=timeout_s).strip()

    def uninstall(
        self, serial: str, package_name: str, keep_data: bool = False, timeout_s: float = 60.0
    ) -> str:
        """Uninstall a package from the device."""
        if not serial:
            raise DeviceError("Missing device serial")
        args = ["-s", serial, "uninstall"]
        if keep_data:
            args.append("-k")
        args.append(package_name)
        self._log.info(
            "adb_uninstall",
            serial=serial,
            package_name=package_name,
            keep_data=keep_data,
            timeout_s=timeout_s,
        )
        return self.run(args, timeout_s=timeout_s).strip()


class AsyncAdbClient(_RateLimitedMixin):
    """Async wrapper around the `adb` CLI for multi-device parallel operations."""

    def __init__(self, adb_path: str = "adb", *, rate_limiter: RateLimiter | None = None) -> None:
        """Create a new async client.

        Args:
            adb_path: Path to the adb binary.
            rate_limiter: Optional throttle applied to every adb invocation.
        """
        self._adb_path = adb_path
        self._rate_limiter = rate_limiter
        self._log = get_logger()

    @property
    def adb_path(self) -> str:
        """Return the adb binary path."""
        return self._adb_path

    async def run_async(self, args: Sequence[str], timeout_s: float = 30.0) -> str:
        """Run an adb command asynchronously and return stdout.

        Args:
            args: adb arguments, excluding the adb binary itself.
            timeout_s: Maximum runtime.

        Returns:
            Command stdout.

        Raises:
            ExternalToolError: If adb is missing, times out, or returns non-zero.
            RateLimitExceeded: If the configured rate limit refuses the operation.
        """
        await self._acquire_rate_limit_async(args)
        start = time.perf_counter()
        self._log.debug(
            "adb_async_run_start", adb_path=self._adb_path, args=list(args), timeout_s=timeout_s
        )
        try:
            proc = await asyncio.create_subprocess_exec(
                self._adb_path,
                *args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                creationflags=NO_CONSOLE_FLAG,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout_s)
        except FileNotFoundError as e:
            self._log.error(
                "adb_async_run_missing", adb_path=self._adb_path, args=list(args), exc_info=True
            )
            raise ExternalToolError(f"adb not found: {self._adb_path}") from e
        except TimeoutError as e:
            if "proc" in locals() and proc.returncode is None:
                proc.kill()
                await proc.wait()
            self._log.error(
                "adb_async_run_timeout",
                adb_path=self._adb_path,
                args=list(args),
                timeout_s=timeout_s,
                exc_info=True,
            )
            raise ExternalToolError(f"adb timed out: {args}") from e

        if proc.returncode != 0:
            stderr_str = stderr.decode("utf-8", errors="replace").strip()
            stdout_str = stdout.decode("utf-8", errors="replace").strip()
            msg = stderr_str or stdout_str or f"adb failed: {args}"
            self._log.error(
                "adb_async_run_failed",
                adb_path=self._adb_path,
                args=list(args),
                rc=proc.returncode,
                elapsed_s=round(time.perf_counter() - start, 6),
                stderr=stderr_str[:400],
                stdout=stdout_str[:400],
            )
            raise ExternalToolError(msg)

        stdout_str = stdout.decode("utf-8", errors="replace")
        self._log.debug(
            "adb_async_run_ok",
            adb_path=self._adb_path,
            args=list(args),
            elapsed_s=round(time.perf_counter() - start, 6),
        )
        return stdout_str

    async def list_devices_async(self) -> list[AdbDevice]:
        """List devices visible to adb asynchronously."""
        out = await self.run_async(["devices", "-l"])
        lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
        devices: list[AdbDevice] = []
        for ln in lines[1:]:
            if ln.startswith("*"):
                continue
            parts = ln.split()
            if len(parts) < 2:
                continue
            serial, state = parts[0], parts[1]
            kv = {}
            for p in parts[2:]:
                if ":" not in p:
                    continue
                k, v = p.split(":", 1)
                kv[k] = v
            devices.append(
                AdbDevice(
                    serial=serial,
                    state=state,
                    model=kv.get("model"),
                    device=kv.get("device"),
                    transport_id=kv.get("transport_id"),
                )
            )
        return devices

    async def connect_async(self, host: str, timeout_s: float = 10.0) -> str:
        """Connect to a TCP/IP device asynchronously.

        Args:
            host: Host:port endpoint.
            timeout_s: Maximum runtime.
        """
        self._log.info("adb_async_connect", host=host, timeout_s=timeout_s)
        return (await self.run_async(["connect", host], timeout_s=timeout_s)).strip()

    async def shell_async(self, serial: str, command: str, timeout_s: float = 30.0) -> str:
        """Run `adb shell` on a device asynchronously and return stdout.

        Args:
            serial: Device serial.
            command: Shell command.
            timeout_s: Maximum runtime.

        Raises:
            DeviceError: If serial is missing.
            ExternalToolError: If adb fails.
        """
        if not serial:
            raise DeviceError("Missing device serial")
        self._log.debug("adb_async_shell", serial=serial, command=command)
        return await self.run_async(["-s", serial, "shell", command], timeout_s=timeout_s)

    async def pull_async(
        self, serial: str, remote: str, local: pathlib.Path, timeout_s: float = 300.0
    ) -> None:
        """Pull a file from device asynchronously.

        Args:
            serial: Device serial.
            remote: Remote path on device.
            local: Local destination path.
            timeout_s: Maximum runtime.

        Raises:
            DeviceError: If serial is missing.
            ExternalToolError: If adb fails.
        """
        if not serial:
            raise DeviceError("Missing device serial")
        self._log.info("adb_async_pull", serial=serial, remote=remote, local=str(local))
        local.parent.mkdir(parents=True, exist_ok=True)
        await self.run_async(["-s", serial, "pull", remote, str(local)], timeout_s=timeout_s)

    async def push_async(
        self, serial: str, local: pathlib.Path, remote: str, timeout_s: float = 300.0
    ) -> None:
        """Push a file to device asynchronously.

        Args:
            serial: Device serial.
            local: Local source path.
            remote: Remote destination path.
            timeout_s: Maximum runtime.

        Raises:
            DeviceError: If serial is missing.
            ExternalToolError: If adb fails.
        """
        if not serial:
            raise DeviceError("Missing device serial")
        self._log.info("adb_async_push", serial=serial, local=str(local), remote=remote)
        if not local.exists():
            raise DeviceError(f"Local file does not exist: {local}")
        await self.run_async(["-s", serial, "push", str(local), remote], timeout_s=timeout_s)
