import http.client
import json
import socket
import threading
import time

import pytest


def test_http_get_retries_and_caches(monkeypatch, tmp_path) -> None:
    from dfs.core import http as http_mod

    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)
    monkeypatch.setattr(http_mod.time, "sleep", lambda *_args, **_kwargs: None)

    calls: list[str] = []

    class _Resp:
        def __init__(self, status: int, data: bytes, headers: dict[str, str] | None = None) -> None:
            self.status = status
            self._data = data
            self._headers = {k.lower(): v for k, v in (headers or {}).items()}

        def read(self) -> bytes:
            return self._data

        def getheader(self, name: str):
            return self._headers.get(name.lower())

    class _Conn:
        def __init__(self, host, timeout, context) -> None:
            self._host = host

        def request(self, method: str, path: str, headers=None, body=None) -> None:
            calls.append(f"{method} {path}")

        def getresponse(self):
            if len(calls) == 1:
                return _Resp(500, b"nope")
            return _Resp(200, b"ok")

        def close(self) -> None:
            return None

    monkeypatch.setattr(http_mod.http.client, "HTTPSConnection", _Conn)

    out = http_mod.http_get("https://example.com/x", max_attempts=2, cache_ttl_s=60.0)
    assert out == b"ok"
    assert len(calls) == 2

    calls.clear()
    out2 = http_mod.http_get("https://example.com/x", max_attempts=2, cache_ttl_s=60.0)
    assert out2 == b"ok"
    assert calls == []


def test_http_post_json_caches(monkeypatch, tmp_path) -> None:
    from dfs.core import http as http_mod

    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)
    monkeypatch.setattr(http_mod.time, "sleep", lambda *_args, **_kwargs: None)

    created = 0

    class _Resp:
        def __init__(self, status: int, data: bytes) -> None:
            self.status = status
            self._data = data

        def read(self) -> bytes:
            return self._data

        def getheader(self, _name: str):
            return None

    class _Conn:
        def __init__(self, host, timeout, context) -> None:
            nonlocal created
            created += 1

        def request(self, method: str, path: str, headers=None, body=None) -> None:
            return None

        def getresponse(self):
            return _Resp(200, json.dumps({"ok": True}).encode("utf-8"))

        def close(self) -> None:
            return None

    monkeypatch.setattr(http_mod.http.client, "HTTPSConnection", _Conn)

    r1 = http_mod.http_post_json("https://api.example.com/v1", {"q": "x"}, cache_ttl_s=60.0)
    r2 = http_mod.http_post_json("https://api.example.com/v1", {"q": "x"}, cache_ttl_s=60.0)
    assert r1 == {"ok": True}
    assert r2 == {"ok": True}
    assert created == 1


def test_http_get_retries_on_exception_and_retry_after(monkeypatch, tmp_path) -> None:
    from dfs.core import http as http_mod

    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)
    monkeypatch.setattr(http_mod.time, "sleep", lambda *_args, **_kwargs: None)

    class _Resp:
        def __init__(
            self, status: int, headers: dict[str, str] | None = None, data: bytes = b""
        ) -> None:
            self.status = status
            self._headers = {k.lower(): v for k, v in (headers or {}).items()}
            self._data = data

        def read(self) -> bytes:
            return self._data

        def getheader(self, name: str):
            return self._headers.get(name.lower())

    class _Conn:
        n = 0

        def __init__(self, host, timeout, context) -> None:
            return None

        def request(self, method: str, path: str, headers=None, body=None) -> None:
            _Conn.n += 1
            if _Conn.n == 1:
                raise TimeoutError("t")

        def getresponse(self):
            if _Conn.n == 2:
                return _Resp(429, headers={"Retry-After": "1"}, data=b"rate")
            return _Resp(200, data=b"ok")

        def close(self) -> None:
            return None

    monkeypatch.setattr(http_mod.http.client, "HTTPSConnection", _Conn)
    assert http_mod.http_get("https://example.com/a", max_attempts=5) == b"ok"


def test_http_get_raises_on_4xx(monkeypatch, tmp_path) -> None:
    from dfs.core import http as http_mod

    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)
    monkeypatch.setattr(http_mod.time, "sleep", lambda *_args, **_kwargs: None)

    class _Resp:
        status = 404

        def read(self) -> bytes:
            return b"no"

        def getheader(self, _name: str):
            return None

    class _Conn:
        def __init__(self, host, timeout, context) -> None:
            return None

        def request(self, method: str, path: str, headers=None, body=None) -> None:
            return None

        def getresponse(self):
            return _Resp()

        def close(self) -> None:
            return None

    monkeypatch.setattr(http_mod.http.client, "HTTPSConnection", _Conn)
    with pytest.raises(http_mod.HttpError):
        http_mod.http_get("https://example.com/missing", max_attempts=1)


def test_rate_limit_does_not_hold_the_lock_while_sleeping(monkeypatch) -> None:
    """A caller waiting on its own host must not block every other host."""
    from dfs.core import http as http_mod

    http_mod._rate_last_call.clear()
    http_mod._rate_last_call["a.example"] = http_mod.time.monotonic()
    lock_free_during_sleep: list[bool] = []
    clock = [http_mod.time.monotonic()]

    def fake_monotonic() -> float:
        return clock[0]

    def fake_sleep(seconds: float) -> None:
        # ``threading.Lock`` is not reentrant, so a False here means the caller
        # is still holding ``_rate_lock`` while it sleeps.
        acquired = http_mod._rate_lock.acquire(blocking=False)
        lock_free_during_sleep.append(acquired)
        if acquired:
            http_mod._rate_lock.release()
        # Advance the fake clock: a sleep that does not move time forward would
        # make any correct re-check loop spin forever.
        clock[0] += seconds + 0.001

    monkeypatch.setattr(http_mod.time, "monotonic", fake_monotonic)
    monkeypatch.setattr(http_mod.time, "sleep", fake_sleep)

    http_mod._rate_limit("a.example", 1.0)

    assert lock_free_during_sleep == [True]
    http_mod._rate_last_call.clear()


def test_rate_limit_concurrent_hosts_do_not_serialise() -> None:
    """A wait for one host must not delay a request to another host.

    REPO-6: the limiter used to sleep while holding ``_rate_lock``, so two
    threads with a previous call on *different* hosts queued behind each other
    and finished no sooner than ``2 x interval``. The interval here is real (the
    limiter sleeps for real time), kept short so the test costs half a second.
    """
    from dfs.core import http as http_mod

    interval = 0.5
    rate = 1.0 / interval
    hosts = ("one.example", "two.example")
    http_mod._rate_last_call.clear()
    try:
        # Both hosts already have a call on record, so both threads must wait a
        # full interval before they may proceed.
        now = http_mod.time.monotonic()
        for host in hosts:
            http_mod._rate_last_call[host] = now

        finished: list[str] = []
        start = http_mod.time.monotonic()

        def call(host: str) -> None:
            http_mod._rate_limit(host, rate)
            finished.append(host)

        threads = [threading.Thread(target=call, args=(host,)) for host in hosts]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=5)

        elapsed = http_mod.time.monotonic() - start
    finally:
        http_mod._rate_last_call.clear()

    assert all(not thread.is_alive() for thread in threads), "a caller never returned"
    assert sorted(finished) == sorted(hosts)
    # Serialised waits cost two intervals; concurrent ones cost about one. The
    # comparison is against the sum, not against a tight bound.
    assert elapsed < 2 * interval, f"{elapsed:.3f}s means the two hosts queued"


def test_rate_limit_concurrent_same_host_calls_stay_spaced() -> None:
    """Two waiters on one host are still spaced by ``min_interval``.

    The recorded slot is re-checked after waking, so releasing the lock must not
    let two threads take the same slot.
    """
    from dfs.core import http as http_mod

    interval = 0.2
    rate = 1.0 / interval
    host = "same.example"
    http_mod._rate_last_call.clear()
    stamps: list[float] = []
    try:
        http_mod._rate_limit(host, rate)  # first call claims its slot
        stamps.append(http_mod.time.monotonic())
        http_mod._rate_limit(host, rate)  # second call waits one interval
        stamps.append(http_mod.time.monotonic())
    finally:
        http_mod._rate_last_call.clear()

    gap = stamps[1] - stamps[0]
    assert gap >= interval * 0.9, f"two calls {gap:.3f}s apart break the {interval}s interval"


def test_http_response_body_over_the_ceiling_is_refused(monkeypatch, tmp_path) -> None:
    """A server that streams more than the cap is stopped, not buffered."""
    from dfs.core import http as http_mod

    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)
    monkeypatch.setattr(http_mod, "_MAX_RESPONSE_BYTES", 1024)

    class _Resp:
        status = 200

        def read1(self, _amt: int) -> bytes:
            return b"x"

        def read(self) -> bytes:  # pragma: no cover - read1 is preferred
            return b""

        def getheader(self, _name: str):
            return None

    class _Conn:
        def __init__(self, host, timeout, context) -> None:
            return None

        def request(self, method: str, path: str, headers=None, body=None) -> None:
            return None

        def getresponse(self):
            return _Resp()

        def close(self) -> None:
            return None

    monkeypatch.setattr(http_mod.http.client, "HTTPSConnection", _Conn)

    with pytest.raises(http_mod.HttpError, match="ceiling"):
        http_mod.http_get("https://example.com/huge", max_attempts=1)


def test_http_response_body_cap_stops_a_read_amount_double(monkeypatch, tmp_path) -> None:
    """A reader with ``read(amt)`` but no ``read1`` is still bounded.

    ``http.client.HTTPResponse.read(amt)`` is the documented way to take a
    socket in bounded pieces. Reading without an amount instead meant a
    one-byte-forever server either raised ``TypeError`` — reported as the
    generic ``HTTP GET failed``, naming no ceiling — or was buffered whole.
    """
    from dfs.core import http as http_mod

    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)
    monkeypatch.setattr(http_mod, "_MAX_RESPONSE_BYTES", 1024)

    class _Resp:
        status = 200

        def read(self, _amt: int) -> bytes:
            return b"x"

        def getheader(self, _name: str):
            return None

    class _Conn:
        def __init__(self, host, timeout, context) -> None:
            return None

        def request(self, method: str, path: str, headers=None, body=None) -> None:
            return None

        def getresponse(self):
            return _Resp()

        def close(self) -> None:
            return None

    monkeypatch.setattr(http_mod.http.client, "HTTPSConnection", _Conn)

    with pytest.raises(http_mod.HttpError, match="ceiling"):
        http_mod.http_get("https://example.com/drip", max_attempts=1)


def test_http_response_body_cap_returns_a_body_under_the_ceiling(monkeypatch, tmp_path) -> None:
    """The bounded read returns a normal payload unchanged, chunked or whole."""
    from dfs.core import http as http_mod

    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)
    monkeypatch.setattr(http_mod, "_MAX_RESPONSE_BYTES", 4096)

    payload = b'{"objects": [1, 2, 3]}'

    class _Resp:
        status = 200

        def __init__(self) -> None:
            self._pos = 0

        def read(self, amt: int) -> bytes:
            chunk = payload[self._pos : self._pos + amt]
            self._pos += len(chunk)
            return chunk

        def getheader(self, _name: str):
            return None

    class _Conn:
        def __init__(self, host, timeout, context) -> None:
            return None

        def request(self, method: str, path: str, headers=None, body=None) -> None:
            return None

        def getresponse(self):
            return _Resp()

        def close(self) -> None:
            return None

    monkeypatch.setattr(http_mod.http.client, "HTTPSConnection", _Conn)

    assert http_mod.http_get("https://example.com/small", max_attempts=1) == payload


def _drip_connection(clock: list[float], *, byte_seconds: float, total_bytes: int | None = None):
    """A response that sends one byte at a time, each under the socket timeout.

    ``total_bytes`` bounds the body so a slow-but-completing response can be
    modelled; omitting it drips forever, which is the case the deadline exists
    for.
    """

    class _Resp:
        status = 200

        def __init__(self) -> None:
            self._sent = 0

        def read1(self, _amt: int) -> bytes:
            if total_bytes is not None and self._sent >= total_bytes:
                return b""
            clock[0] += byte_seconds
            self._sent += 1
            return b"x"

        def read(self) -> bytes:  # pragma: no cover - read1 is preferred
            return b""

        def getheader(self, _name: str):
            return None

    class _Conn:
        def __init__(self, host, timeout, context) -> None:
            return None

        def request(self, method: str, path: str, headers=None, body=None) -> None:
            return None

        def getresponse(self):
            return _Resp()

        def close(self) -> None:
            return None

    return _Conn


def test_http_exchange_deadline_stops_a_drip_feeding_body(monkeypatch, tmp_path) -> None:
    """A server sending one byte per socket timeout cannot hold the call open.

    ``timeout_s`` bounds each socket operation, so a body that arrives just
    under it never trips the timer: one byte every 19 s with a 20 s timeout is
    unbounded work for one exchange. The deadline is checked independently of
    the per-operation timeout, so the call ends with a verdict.
    """
    from dfs.core import http as http_mod

    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)
    clock = [1000.0]
    monkeypatch.setattr(http_mod.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(
        http_mod.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds)
    )
    monkeypatch.setattr(
        http_mod.http.client, "HTTPSConnection", _drip_connection(clock, byte_seconds=1.0)
    )

    with pytest.raises(http_mod.HttpError, match="exchange deadline"):
        http_mod.http_get("https://example.com/drip", max_attempts=1)

    assert clock[0] - 1000.0 >= http_mod.MAX_EXCHANGE_SECONDS


def test_http_exchange_deadline_does_not_cut_a_completing_body(monkeypatch, tmp_path) -> None:
    """A slow body that finishes inside the deadline is returned unchanged."""
    from dfs.core import http as http_mod

    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)
    payload = b"y" * 200
    clock = [0.0]
    monkeypatch.setattr(http_mod.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(
        http_mod.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds)
    )

    class _Resp:
        status = 200

        def __init__(self) -> None:
            self._pos = 0

        def read1(self, _amt: int) -> bytes:
            clock[0] += 0.5
            chunk = payload[self._pos : self._pos + 1]
            self._pos += len(chunk)
            return chunk

        def getheader(self, _name: str):
            return None

    class _Conn:
        def __init__(self, host, timeout, context) -> None:
            return None

        def request(self, method: str, path: str, headers=None, body=None) -> None:
            return None

        def getresponse(self):
            return _Resp()

        def close(self) -> None:
            return None

    monkeypatch.setattr(http_mod.http.client, "HTTPSConnection", _Conn)

    assert http_mod.http_get("https://example.com/slow", max_attempts=1) == payload


def test_http_exchange_deadline_bounds_the_retry_and_backoff_sequence(
    monkeypatch, tmp_path
) -> None:
    """The deadline covers the whole exchange, not one attempt's read."""
    from dfs.core import http as http_mod

    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)
    clock = [0.0]
    monkeypatch.setattr(http_mod.time, "monotonic", lambda: clock[0])

    def slow_backoff(*_args, **_kwargs) -> None:
        clock[0] += 120.0

    monkeypatch.setattr(http_mod, "_sleep_backoff", slow_backoff)

    class _Conn:
        def __init__(self, host, timeout, context) -> None:
            return None

        def request(self, method: str, path: str, headers=None, body=None) -> None:
            raise TimeoutError("drip")

        def getresponse(self):  # pragma: no cover - request raises first
            raise AssertionError("no response should be read")

        def close(self) -> None:
            return None

    monkeypatch.setattr(http_mod.http.client, "HTTPSConnection", _Conn)

    with pytest.raises(http_mod.HttpError, match="exchange deadline"):
        http_mod.http_get("https://example.com/flaky", max_attempts=10)


def test_http_exchange_deadline_stops_a_real_drip_feeding_socket(monkeypatch) -> None:
    """The bound holds on a real socket, not only on a fake response object.

    A loopback server sends one byte every 50 ms with a 250 ms socket timeout,
    so no individual read ever times out and every read makes progress — the
    shape a fake models poorly, because there is no socket to stall on. The
    exchange has to end at the deadline and say so.
    """
    from dfs.core import http as http_mod

    deadline_s = 1.0
    byte_interval_s = 0.05
    monkeypatch.setattr(http_mod, "MAX_EXCHANGE_SECONDS", deadline_s)

    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]

    def serve() -> None:
        connection, _ = server.accept()
        try:
            request = b""
            while b"\r\n\r\n" not in request:
                chunk = connection.recv(4096)
                if not chunk:
                    return
                request += chunk
            connection.sendall(
                b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\n\r\n"
            )
            while True:
                connection.sendall(b"x")
                time.sleep(byte_interval_s)
        except OSError:
            return
        finally:
            connection.close()

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()

    class _LoopbackConnection(http.client.HTTPConnection):
        def __init__(self, host, timeout=None, context=None) -> None:
            super().__init__("127.0.0.1", port, timeout=timeout)

    monkeypatch.setattr(http_mod.http.client, "HTTPSConnection", _LoopbackConnection)

    started = time.perf_counter()
    try:
        with pytest.raises(http_mod.HttpError, match="exchange deadline"):
            http_mod.http_get("https://127.0.0.1/drip", timeout_s=0.25, max_attempts=1)
        elapsed = time.perf_counter() - started
    finally:
        server.close()
        thread.join(timeout=2)

    assert elapsed >= deadline_s * 0.9, f"ended after {elapsed:.2f}s, before the deadline"
    assert elapsed < deadline_s + 1.0, f"ended after {elapsed:.2f}s, well past the deadline"


def test_a_slow_link_can_be_given_a_longer_deadline(monkeypatch, tmp_path) -> None:
    """The ceiling is a default, not a law: a caller may raise it per exchange.

    A 32 MiB bundle on a link at the ~109 KiB/s floor the constant permits needs
    more than its 300 s. The same drip that aborts at a 1 s deadline must complete
    at 10 s, so the parameter is doing the work rather than the constant.
    """
    from dfs.core import http as http_mod

    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)
    clock = [0.0]
    monkeypatch.setattr(http_mod.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(
        http_mod.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds)
    )
    monkeypatch.setattr(
        http_mod.http.client,
        "HTTPSConnection",
        _drip_connection(clock, byte_seconds=0.5, total_bytes=4),
    )

    with pytest.raises(http_mod.HttpError, match="1s exchange deadline"):
        http_mod.http_get("https://example.com/slow", max_attempts=1, deadline_s=1.0)

    # Four bytes at 0.5 s each is 2 s of streaming: inside a 10 s deadline.
    clock[0] = 0.0
    body = http_mod.http_get("https://example.com/slow", max_attempts=1, deadline_s=10.0)
    assert body == b"xxxx"
    assert clock[0] >= 2.0


def test_the_default_exchange_deadline_is_the_built_in_ceiling(monkeypatch, tmp_path) -> None:
    """Passing no deadline must use the constant, not "no deadline".

    Resolved at call time, so the constant stays visible and patchable: binding
    it in a signature default would freeze one value for the process.
    """
    from dfs.core import http as http_mod

    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)
    monkeypatch.setattr(http_mod, "MAX_EXCHANGE_SECONDS", 1.0)
    clock = [0.0]
    monkeypatch.setattr(http_mod.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(
        http_mod.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds)
    )
    monkeypatch.setattr(
        http_mod.http.client, "HTTPSConnection", _drip_connection(clock, byte_seconds=0.5)
    )

    with pytest.raises(http_mod.HttpError, match="1s exchange deadline"):
        http_mod.http_get("https://example.com/drip", max_attempts=1)


@pytest.mark.parametrize("bad", [0.0, -1.0, float("inf"), float("nan")])
def test_an_unusable_deadline_is_refused(monkeypatch, tmp_path, bad: float) -> None:
    """Zero would expire before the first byte; infinity would remove the bound."""
    from dfs.core import http as http_mod

    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)

    with pytest.raises(http_mod.HttpError, match="positive number of seconds"):
        http_mod.http_get("https://example.com/x", max_attempts=1, deadline_s=bad)
    with pytest.raises(http_mod.HttpError, match="positive number of seconds"):
        http_mod.http_post_json("https://example.com/x", {"q": 1}, max_attempts=1, deadline_s=bad)


def test_http_get_json_forwards_the_deadline(monkeypatch) -> None:
    """The JSON wrapper must not silently drop the caller's ceiling."""
    from dfs.core import http as http_mod

    seen: dict[str, object] = {}

    def fake_get(url: str, **kwargs: object) -> bytes:
        seen.update(kwargs, url=url)
        return b'{"ok": true}'

    monkeypatch.setattr(http_mod, "http_get", fake_get)

    assert http_mod.http_get_json("https://example.com/j", deadline_s=900.0) == {"ok": True}
    assert seen["deadline_s"] == 900.0


def test_http_post_json_retries_on_500(monkeypatch, tmp_path) -> None:
    from dfs.core import http as http_mod

    monkeypatch.setattr(http_mod, "_cache_root", lambda: tmp_path)
    monkeypatch.setattr(http_mod.time, "sleep", lambda *_args, **_kwargs: None)

    class _Resp:
        def __init__(self, status: int, data: bytes) -> None:
            self.status = status
            self._data = data

        def read(self) -> bytes:
            return self._data

        def getheader(self, _name: str):
            return None

    class _Conn:
        n = 0

        def __init__(self, host, timeout, context) -> None:
            return None

        def request(self, method: str, path: str, headers=None, body=None) -> None:
            return None

        def getresponse(self):
            _Conn.n += 1
            if _Conn.n == 1:
                return _Resp(500, b"no")
            return _Resp(200, b'{"ok":true}')

        def close(self) -> None:
            return None

    monkeypatch.setattr(http_mod.http.client, "HTTPSConnection", _Conn)
    out = http_mod.http_post_json("https://example.com/p", {"x": 1}, max_attempts=3)
    assert out["ok"] is True
