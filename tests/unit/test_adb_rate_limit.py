"""The configured ADB rate limiter is actually applied (scan finding F-3).

Before this, `dfs/core/rate_limiter.py` was implemented, unit-tested,
config-exposed and documented, and **nothing called it**: `rate_limit_per_device`
and `rate_limit_global` had no effect, and the user manual's promise of
"concurrency throttling to protect ADB daemon stability" never happened.

The intent check for F-3 scanned all 511 `.py` files in both predecessor
repositories and found no production call site — so this is unfinished wiring, and
the fix is to wire it rather than to delete the module.
"""

from __future__ import annotations

import asyncio
import pathlib
import subprocess
from collections.abc import Sequence

import pytest

from dfs.core.adb import AdbClient, AsyncAdbClient
from dfs.core.config import DfsConfig, LoadedConfig
from dfs.core.exceptions import RateLimitExceeded
from dfs.core.rate_limiter import RateLimiter


class _SpyLimiter(RateLimiter):
    """Records every acquire() call and can refuse on demand."""

    def __init__(self, *, allow: bool = True, **kwargs: object) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self.calls: list[str] = []
        self._allow = allow

    def acquire(self, serial: str, timeout_s: float = 10.0) -> bool:
        self.calls.append(serial)
        return self._allow


@pytest.fixture
def ran(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """Capture subprocess invocations instead of shelling out to adb."""
    calls: list[list[str]] = []

    def fake_run(cmd: Sequence[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append(list(cmd))
        return subprocess.CompletedProcess(list(cmd), 0, stdout="ok\n", stderr="")

    monkeypatch.setattr("dfs.core.adb.subprocess.run", fake_run)
    return calls


class TestAcquisitionIsGated:
    def test_run_acquires_before_executing(self, ran: list[list[str]]) -> None:
        limiter = _SpyLimiter(per_device_limit=1, global_limit=1)
        client = AdbClient(rate_limiter=limiter)

        client.run(["-s", "ABC123", "shell", "id"])

        assert limiter.calls == ["ABC123"]
        assert ran, "the command should still have been executed"

    def test_serial_is_read_from_the_s_flag(self, ran: list[list[str]]) -> None:
        limiter = _SpyLimiter()
        client = AdbClient(rate_limiter=limiter)

        client.run(["-s", "SERIAL-9", "shell", "wm", "size"])

        assert limiter.calls == ["SERIAL-9"]

    def test_two_serials_do_not_share_a_bucket(self, ran: list[list[str]]) -> None:
        limiter = _SpyLimiter()
        client = AdbClient(rate_limiter=limiter)

        client.run(["-s", "ALPHA", "shell", "true"])
        client.run(["-s", "BETA", "shell", "true"])

        assert limiter.calls == ["ALPHA", "BETA"]

    def test_operations_without_a_serial_still_go_through_one_key(
        self, ran: list[list[str]]
    ) -> None:
        """`adb devices` has no target: it must not bypass the limiter entirely."""
        limiter = _SpyLimiter()
        client = AdbClient(rate_limiter=limiter)

        client.run(["devices", "-l"])
        client.run(["connect", "192.0.2.1:5555"])

        assert len(limiter.calls) == 2
        assert limiter.calls[0] == limiter.calls[1]
        # A shared key, not something derived from the arguments.
        assert limiter.calls[0] not in {"devices", "connect"}


class TestRefusalIsLoud:
    def test_refused_operation_raises_and_does_not_execute(self, ran: list[list[str]]) -> None:
        """A throttled operation must not look like a completed one."""
        limiter = _SpyLimiter(allow=False)
        client = AdbClient(rate_limiter=limiter)

        with pytest.raises(RateLimitExceeded) as exc_info:
            client.run(["-s", "ABC123", "shell", "id"])

        assert ran == [], "a refused operation must not reach adb"
        assert "ABC123" in str(exc_info.value)


class TestNoLimiterMeansNoChange:
    def test_default_client_is_unthrottled(self, ran: list[list[str]]) -> None:
        """Constructing an AdbClient directly keeps working exactly as before."""
        client = AdbClient()

        assert client.run(["-s", "ABC123", "shell", "id"]) == "ok\n"
        assert ran


class TestAsyncPathIsCovered:
    def test_async_client_acquires_too(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """The async client is a separate class: it needs the same gate."""
        limiter = _SpyLimiter()
        created: list[list[str]] = []

        class _Proc:
            returncode = 0

            async def communicate(self) -> tuple[bytes, bytes]:
                return b"ok\n", b""

        async def fake_exec(*cmd: str, **kwargs: object) -> _Proc:
            created.append(list(cmd))
            return _Proc()

        monkeypatch.setattr("dfs.core.adb.asyncio.create_subprocess_exec", fake_exec)

        out = asyncio.run(
            AsyncAdbClient(rate_limiter=limiter).run_async(["-s", "ASYNC-1", "shell", "id"])
        )

        assert out == "ok\n"
        assert limiter.calls == ["ASYNC-1"]
        assert created, "the command should still have been executed"

    def test_async_client_refusal_is_loud_too(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A refused async operation must not reach adb either."""
        created: list[list[str]] = []

        async def fake_exec(*cmd: str, **kwargs: object) -> object:
            created.append(list(cmd))
            raise AssertionError("a refused operation must not spawn adb")

        monkeypatch.setattr("dfs.core.adb.asyncio.create_subprocess_exec", fake_exec)
        client = AsyncAdbClient(rate_limiter=_SpyLimiter(allow=False))

        with pytest.raises(RateLimitExceeded):
            asyncio.run(client.run_async(["-s", "ASYNC-2", "shell", "id"]))

        assert created == []


class TestAppContextWiring:
    def test_limiter_is_built_from_config(self) -> None:
        """The two config keys are the ones that reach the limiter (F-3 R1)."""
        from dfs_headless_cli.main import AppContext

        loaded = LoadedConfig(
            config=DfsConfig(rate_limit_per_device=3, rate_limit_global=7),
            path=None,
        )

        ctx = AppContext(loaded)

        limiter = ctx.adb._rate_limiter
        assert limiter is not None, "AppContext must hand a limiter to AdbClient"
        assert limiter.per_device_limit == 3
        assert limiter.global_limit == 7

    def test_config_defaults_match_the_documented_defaults(self) -> None:
        cfg = DfsConfig()
        assert cfg.rate_limit_per_device == 10
        assert cfg.rate_limit_global == 50

    def test_app_context_does_not_read_the_environment_singleton(self) -> None:
        """get_rate_limiter() caches one process-wide bucket set from env vars.

        Building the limiter from config (rather than via that singleton) keeps two
        AppContexts with different configs independent, which matters for tests and
        for any caller that reloads config.
        """
        from dfs.core.rate_limiter import get_rate_limiter
        from dfs_headless_cli.main import AppContext

        first = AppContext(LoadedConfig(config=DfsConfig(rate_limit_per_device=1), path=None))
        second = AppContext(LoadedConfig(config=DfsConfig(rate_limit_per_device=9), path=None))

        assert first.adb._rate_limiter is not second.adb._rate_limiter
        assert second.adb._rate_limiter.per_device_limit == 9
        assert get_rate_limiter is not None  # the env-based helper still exists


def test_serial_parsing_helper_is_total() -> None:
    """`-s` with no following value must not raise (defensive, adb args are arbitrary)."""
    limiter = _SpyLimiter()
    client = AdbClient(rate_limiter=limiter)
    key = client._rate_limit_key(["-s"])
    assert isinstance(key, str)


def test_pathlib_is_not_needed_for_the_key() -> None:
    """Guard: the key is a plain string, never a Path (log/compare friendly)."""
    client = AdbClient(rate_limiter=_SpyLimiter())
    key = client._rate_limit_key(["-s", "STR-1", "shell", "true"])
    assert type(key) is str
    assert not isinstance(key, pathlib.Path)
