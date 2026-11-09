import json
import types


def test_hooks_scripts() -> None:
    from dfs.modules.runtime.hooks import (
        get_builtin_runtime_script,
        list_builtin_runtime_scripts,
        root_bypass_script,
        ssl_pinning_bypass_script,
        suggest_builtin_runtime_scripts,
    )

    assert "ssl_bypass" in ssl_pinning_bypass_script()
    assert "root_bypass" in root_bypass_script()
    assert {item["name"] for item in list_builtin_runtime_scripts()} >= {
        "ssl_bypass",
        "root_bypass",
        "debug_bypass",
        "crypto_intercept",
    }
    assert get_builtin_runtime_script("ssl-bypass")["name"] == "ssl_bypass"
    assert suggest_builtin_runtime_scripts("com.secure.bank.app")


def test_method_tracer_script() -> None:
    from dfs.modules.runtime.tracer import method_tracer_script

    out = method_tracer_script("com.example.Class", "m")
    assert "com.example.Class" in out
    assert "m" in out


def test_memory_search_and_heap_dump(monkeypatch) -> None:
    from dfs.modules.runtime import memory as mem_mod

    class _Script:
        def on(self, _event: str, handler):
            handler(
                {
                    "type": "send",
                    "payload": json.dumps({"hits": ["0x1"], "ok": True, "output_path": "/tmp/x"}),
                },
                None,
            )
            return None

    class _Mgr:
        def __init__(self, device_id=None) -> None:
            _ = device_id

        def spawn_and_attach(self, _app_id: str):
            return 0, object(), None

        def load_script(self, _session, _script: str, on_message=None):
            script = _Script()
            if on_message is not None:
                script.on("message", on_message)
            return script

    monkeypatch.setattr(mem_mod, "FridaManager", _Mgr)

    out = mem_mod.memory_search("app", "abc")
    payload = json.loads(out)
    assert payload["hits"] == ["0x1"]
    assert payload["status"] == "pass"
    assert payload["hit_count"] == 1
    assert payload["runtime_dashboard"]["mode"] == "memory-search"
    out2 = mem_mod.heap_dump("app", "/tmp/heap.hprof")
    payload2 = json.loads(out2)
    assert payload2["output_path"] == "/tmp/x"
    assert payload2["status"] == "pass"
    assert payload2["remote_output_path"] == "/tmp/heap.hprof"
    assert payload2["runtime_dashboard"]["mode"] == "heap-dump"


def test_spawn_and_attach_falls_back_to_gadget_attach() -> None:
    """On a jailed device, gadget-mode apps cannot be spawned; the manager
    must fall back to attaching the running process by label alias."""
    import pytest

    from dfs.modules.runtime import frida_manager as fm_mod

    class _FakeProc:
        def __init__(self, pid: int, name: str) -> None:
            self.pid = pid
            self.name = name

    class _Device:
        def spawn(self, app_id: list[str]):
            raise RuntimeError("need Gadget to attach on jailed Android")

        def get_process(self, name: str):
            raise RuntimeError(f"unable to find process with name '{name}'")

        def enumerate_processes(self):
            return [_FakeProc(111, "system_server"), _FakeProc(222, "InjectionProbe")]

        def attach(self, pid: int):
            assert pid == 222
            return object()

    class _Mgr(fm_mod.FridaManager):
        def __init__(self) -> None:
            self._device_id = None
            self._frida = None

        def _device(self):
            return _Device()

        def _lookup_errors(self):
            return (RuntimeError,)

    mgr = _Mgr()
    handle, session, pending = mgr.spawn_and_attach("com.injection.probe")
    assert handle.pid == 222
    assert handle.app_id == "com.injection.probe"
    assert session is not None
    assert pending is None  # gadget fallback attaches to a live process


def test_attach_running_raises_actionable_error_when_absent() -> None:
    """If neither the package id nor a label alias matches, the manager must
    raise FridaError with a hint to launch the app first."""
    import pytest

    from dfs.modules.runtime import frida_manager as fm_mod

    class _Device:
        def get_process(self, name: str):
            raise RuntimeError(f"unable to find process with name '{name}'")

        def enumerate_processes(self):
            return []

    class _Mgr(fm_mod.FridaManager):
        def __init__(self) -> None:
            self._device_id = None
            self._frida = None

        def _device(self):
            return _Device()

        def _lookup_errors(self):
            return (RuntimeError,)

    with pytest.raises(fm_mod.FridaError, match="launch the app on the device first"):
        _Mgr().attach_running("com.missing.app")


def test_runtime_preflight_includes_readiness_and_compatibility() -> None:
    from dfs.modules.runtime._session_manager_preflight import runtime_preflight

    class _Mgr:
        def __init__(self, device_id=None) -> None:
            self.device_id = device_id

        def describe_device(self) -> dict[str, str]:
            return {"id": self.device_id or "usb", "name": "Demo", "type": "usb"}

        def application_available(self, _app_id: str) -> bool:
            return True

        def running_pid(self, _app_id: str) -> int:
            return 4242

    payload = runtime_preflight(
        app_id="app",
        device_id="usb",
        attach_mode="attach",
        session_kind="bypass_ssl",
        manager_factory=_Mgr,
    )
    assert payload["status"] == "warn"
    assert payload["readiness"]["ready"] is True
    assert payload["compatibility"]["status"] == "warn"
    assert any(
        finding["rule_id"] == "ssl-attach-misses-early-hooks"
        for finding in payload["compatibility"]["findings"]
    )
    assert payload["suggested_builtin_scripts"]
    assert payload["runtime_dashboard"]["mode"] == "preflight"


def test_frida_manager_spawns_defers_resume(monkeypatch) -> None:
    """Regression: spawn_and_attach must NOT resume the process before the
    caller loads its script — on fast devices Activity.onCreate fired before
    early hooks existed, so hooks silently never saw calls."""
    from dfs.modules.runtime import frida_manager as fm_mod

    resumed: list[int] = []

    class _Device:
        def spawn(self, _args):
            return 123

        def attach(self, _pid):
            return object()

        def resume(self, pid):
            resumed.append(pid)

        def get_process(self, _app_id):
            return types.SimpleNamespace(pid=321)

    fake_frida = types.SimpleNamespace(
        get_usb_device=lambda timeout=0: _Device(), get_device=lambda _id: _Device()
    )
    monkeypatch.setitem(__import__("sys").modules, "frida", fake_frida)

    mgr = fm_mod.FridaManager()
    handle, session, pending_resume = mgr.spawn_and_attach("app")
    assert handle.pid == 123
    assert session is not None
    assert resumed == []  # still suspended — hooks get a chance to install
    pending_resume()
    assert resumed == [123]


def _reset_bridge_state(monkeypatch) -> None:
    import dfs.modules.runtime.frida_manager as fm_mod

    monkeypatch.setattr(fm_mod, "_PREAMBLE_CACHE", None)
    monkeypatch.setattr(fm_mod, "_PREAMBLE_LOADED", False)


def test_load_script_prepends_java_bridge(monkeypatch) -> None:
    import types

    from dfs.modules.runtime import frida_manager as fm_mod

    _reset_bridge_state(monkeypatch)
    created: dict = {}

    class _Script:
        def on(self, *_args):
            return None

        def load(self):
            return None

    class _Session:
        def create_script(self, source, **kwargs):
            created["source"] = source
            created["runtime"] = kwargs.get("runtime")
            return _Script()

    fake_frida = types.SimpleNamespace(
        get_usb_device=lambda timeout=0: object(), get_device=lambda _id: object()
    )
    monkeypatch.setitem(__import__("sys").modules, "frida", fake_frida)

    mgr = fm_mod.FridaManager()
    source = "Java.perform(function() {});"
    script = mgr.load_script(_Session(), source)
    assert isinstance(script, _Script)
    assert created["runtime"] == "v8"
    assert "globalThis.Java" in created["source"]
    assert created["source"].endswith(source)


def test_load_script_skips_bridge_for_non_java_scripts(monkeypatch) -> None:
    import types

    from dfs.modules.runtime import frida_manager as fm_mod

    _reset_bridge_state(monkeypatch)
    created: dict = {}

    class _Script:
        def on(self, *_args):
            return None

        def load(self):
            return None

    class _Session:
        def create_script(self, source, **kwargs):
            created["source"] = source
            return _Script()

    fake_frida = types.SimpleNamespace(
        get_usb_device=lambda timeout=0: object(), get_device=lambda _id: object()
    )
    monkeypatch.setitem(__import__("sys").modules, "frida", fake_frida)

    mgr = fm_mod.FridaManager()
    source = "rpc.exports.ping = function() { return 1; };"
    mgr.load_script(_Session(), source)
    assert created["source"] == source


def test_java_bridge_asset_ships() -> None:
    from dfs.modules.runtime import frida_manager as fm_mod

    asset = fm_mod._BRIDGE_DIR / fm_mod._BRIDGE_ASSET
    assert asset.is_file(), f"missing bridge asset: {asset}"
    content = asset.read_text(encoding="utf-8")
    assert "globalThis.Java" in content
    # Regression guards: frida-compile wraps bundles in a "📦/✄" header with an
    # embedded source map and an `export default` ESM tail. Either one breaks
    # prepending: frida treats the header marker as a self-contained bundle and
    # drops everything after it (user code never runs), and an export statement
    # flips the whole script into deferred module semantics.
    assert "\u2704" not in content, "asset still carries the frida-compile bundle header"
    assert "export default" not in content, "asset is still an ES module (deferred evaluation)"


def _captured_scripts(monkeypatch) -> dict[str, str]:
    from dfs.modules.runtime import memory as mem_mod

    seen: dict[str, str] = {}

    class _Mgr:
        def __init__(self, device_id=None) -> None:
            _ = device_id

        def spawn_and_attach(self, _app_id: str):
            return 0, object(), None

        def load_script(self, _session, script: str, on_message=None):
            _ = on_message
            seen["source"] = script
            return None

    monkeypatch.setattr(mem_mod, "FridaManager", _Mgr)
    return seen


def test_a_pattern_with_a_quote_is_a_valid_js_string(monkeypatch) -> None:
    """Interpolated raw, 'don`t' produced a SyntaxError and a silent zero-hit scan."""
    from dfs.modules.runtime import memory as mem_mod

    seen = _captured_scripts(monkeypatch)

    payload = json.loads(mem_mod.memory_search("app", "don't", timeout_s=0.0))

    assert payload["status"] == "warn"
    assert json.dumps("don't") in seen["source"]
    assert "var pat = 'don't'" not in seen["source"]
    assert json.dumps("don't") in seen["source"].split("send(JSON.stringify(")[1]


def test_a_heap_dump_path_with_a_quote_is_a_valid_js_string(monkeypatch) -> None:
    from dfs.modules.runtime import memory as mem_mod

    seen = _captured_scripts(monkeypatch)
    path = r"C:\tmp\it's.hprof"

    mem_mod.heap_dump("app", path, timeout_s=0.0)

    assert json.dumps(path) in seen["source"]
    assert "dumpHprofData('C:" not in seen["source"]


def _cleanup_manager(monkeypatch, *, send_payload=None, fail_load: bool = False):
    """Fake manager that records teardown of the session and script."""
    from dfs.modules.runtime import memory as mem_mod

    state = {"detached": 0, "unloaded": 0}

    class _Session:
        def detach(self) -> None:
            state["detached"] += 1

    class _Script:
        def on(self, _event, handler) -> None:
            if send_payload is not None:
                handler(send_payload, None)

        def unload(self) -> None:
            state["unloaded"] += 1

    class _Mgr:
        def __init__(self, device_id=None) -> None:
            _ = device_id

        def spawn_and_attach(self, _app_id: str):
            return 0, _Session(), None

        def load_script(self, _session, _source, on_message=None):
            if fail_load:
                raise RuntimeError("load failed")
            return _Script()

    monkeypatch.setattr(mem_mod, "FridaManager", _Mgr)
    return state


def test_memory_search_detaches_the_session_after_a_timeout(monkeypatch) -> None:
    """The scan must not keep running on the device after the call returns."""
    from dfs.modules.runtime import memory as mem_mod

    state = _cleanup_manager(monkeypatch)

    payload = json.loads(mem_mod.memory_search("app", "abc", timeout_s=0.0))

    assert payload["timed_out"] is True
    assert state == {"detached": 1, "unloaded": 1}


def test_heap_dump_detaches_the_session(monkeypatch) -> None:
    from dfs.modules.runtime import memory as mem_mod

    state = _cleanup_manager(
        monkeypatch,
        send_payload={
            "type": "send",
            "payload": json.dumps({"ok": True, "output_path": "/tmp/x"}),
        },
    )

    json.loads(mem_mod.heap_dump("app", "/tmp/x"))

    assert state == {"detached": 1, "unloaded": 1}


def test_memory_search_detaches_when_the_script_cannot_load(monkeypatch) -> None:
    import pytest

    from dfs.modules.runtime import memory as mem_mod

    state = _cleanup_manager(monkeypatch, fail_load=True)

    with pytest.raises(RuntimeError, match="load failed"):
        mem_mod.memory_search("app", "abc")

    assert state == {"detached": 1, "unloaded": 0}
