from __future__ import annotations

import dataclasses
import pathlib
import re
from collections.abc import Callable
from typing import Any

_BRIDGE_DIR = pathlib.Path(__file__).resolve().parent / "_bridge"
_BRIDGE_ASSET = "java-bridge-preamble.js"
_JAVA_USAGE_RE = re.compile(r"\bJava\s*\.")
_PREAMBLE_CACHE: str | None = None
_PREAMBLE_LOADED = False


class FridaError(RuntimeError):
    pass


def _require_frida() -> Any:
    try:
        import frida
    except ImportError as e:
        raise FridaError("frida is required (install extras: dfs[frida])") from e
    return frida


@dataclasses.dataclass(frozen=True)
class FridaSessionHandle:
    pid: int
    app_id: str


class FridaManager:
    def __init__(self, device_id: str | None = None) -> None:
        self._device_id = device_id
        self._frida = _require_frida()

    @property
    def device_id(self) -> str | None:
        return self._device_id

    def _device(self) -> Any:
        if self._device_id:
            return self._frida.get_device(self._device_id)
        return self._frida.get_usb_device(timeout=5)

    def _lookup_errors(self) -> tuple[type[BaseException], ...]:
        candidates = [AttributeError, LookupError, OSError, RuntimeError, TypeError, ValueError]
        for name in (
            "TransportError",
            "TimedOutError",
            "ServerNotRunningError",
            "ProcessNotFoundError",
            "InvalidOperationError",
            "InvalidArgumentError",
            "PermissionDeniedError",
            "NotSupportedError",
        ):
            candidate = getattr(self._frida, name, None)
            if isinstance(candidate, type) and issubclass(candidate, BaseException):
                candidates.append(candidate)
        return tuple(candidates)

    def describe_device(self) -> dict[str, Any]:
        device = self._device()
        return {
            "id": getattr(device, "id", self._device_id),
            "name": getattr(device, "name", None),
            "type": getattr(device, "type", None),
        }

    def application_available(self, app_id: str) -> bool:
        device = self._device()
        enumerate_applications = getattr(device, "enumerate_applications", None)
        if not callable(enumerate_applications):
            return False
        try:
            return any(
                getattr(app, "identifier", None) == app_id for app in enumerate_applications()
            )
        except self._lookup_errors():
            return False

    def running_pid(self, app_id: str) -> int | None:
        device = self._device()
        try:
            return int(device.get_process(app_id).pid)
        except self._lookup_errors():
            return None

    def spawn_and_attach(
        self, app_id: str
    ) -> tuple[FridaSessionHandle, Any, Callable[[], None] | None]:
        """Spawn *app_id* suspended and attach to it.

        Returns ``(handle, session, pending_resume)``. The process is left
        suspended on purpose: the caller must load its instrumentation
        script first and only then invoke ``pending_resume()``. Resuming
        inside this method raced the script load on fast devices —
        ``Activity.onCreate`` fired before hooks existed, so early hooks
        silently never saw calls.

        In the gadget fallback (attach to an already-running process) the
        third element is ``None`` — the process is already live.
        """
        device = self._device()
        try:
            pid = device.spawn([app_id])
        except self._lookup_errors():
            # Gadget-mode apps (frida-gadget embedded in the APK) cannot be
            # spawned by a jailed device: the process must already be running
            # and listening. Fall back to attaching to the live process.
            handle, session = self.attach_running(app_id)
            return handle, session, None
        session = device.attach(pid)

        def _resume() -> None:
            device.resume(pid)

        return FridaSessionHandle(pid=int(pid), app_id=app_id), session, _resume

    def spawn_and_attach_resuming(self, app_id: str) -> tuple[FridaSessionHandle, Any]:
        """Convenience wrapper: spawn, load a no-op starter script, resume.

        For callers that only need the process running (no early hooks), or
        that cannot defer resume. Early-hook callers must use
        :meth:`spawn_and_attach` directly and resume after script load.
        """
        handle, session, pending = self.spawn_and_attach(app_id)
        if pending is not None:
            pending()
        return handle, session

    def attach_running(self, app_id: str) -> tuple[FridaSessionHandle, Any]:
        device = self._device()
        try:
            pid = int(device.get_process(app_id).pid)
        except self._lookup_errors():
            # Gadget-mode processes often register under the app label rather
            # than the package id (and only appear while the app is running).
            # e.g. package com.injection.probe shows up as "InjectionProbe".
            parts = app_id.split(".")
            candidates = {"Gadget", app_id, parts[-1]}
            for depth in range(1, len(parts)):
                tail = "".join(part.title() for part in parts[depth:])
                candidates.add(tail)
                candidates.add(" ".join(parts[depth:]))
            pid = None
            try:
                for proc in device.enumerate_processes():
                    if proc.name in candidates:
                        pid = int(proc.pid)
                        break
            except self._lookup_errors():
                pid = None
            if pid is None:
                raise FridaError(
                    f"No running process found for '{app_id}'. For gadget-mode apps, "
                    "launch the app on the device first, then retry."
                ) from None
        session = device.attach(pid)
        return FridaSessionHandle(pid=pid, app_id=app_id), session

    def _with_java_bridge(self, source: str) -> str:
        """Prepend the compiled Java bridge to scripts that reference ``Java.``.

        Frida 17 removed the built-in Java/ObjC bridges from both JS runtimes:
        a raw ``Java.perform(...)`` script now dies with
        ``ReferenceError: Java is not defined``. The bridge ships as a
        frida-compiled bundle (``_bridge/java-bridge-preamble.js``, built from
        the ``frida-java-bridge`` npm package) that assigns the bridge to
        ``globalThis.Java``; prepending it restores the pre-17 contract for
        engine-generated scripts. The bundle is generated, so it is not editable
        here: its hash, the upstream package it came from, the recipe to rebuild
        it and the condition that justifies building the Node toolchain are all
        recorded in ``_bridge/java-bridge-preamble.provenance.txt``, checked by
        ``scripts/pin_frida_bridge.py``. Note this shifts user-script line numbers
        in error stack traces by the preamble's length — accepted tradeoff.
        """
        global _PREAMBLE_CACHE, _PREAMBLE_LOADED
        if not _JAVA_USAGE_RE.search(source):
            return source
        if not _PREAMBLE_LOADED:
            _PREAMBLE_LOADED = True
            asset = _BRIDGE_DIR / _BRIDGE_ASSET
            try:
                _PREAMBLE_CACHE = asset.read_text(encoding="utf-8")
            except OSError:
                _PREAMBLE_CACHE = None
        if _PREAMBLE_CACHE is None:
            # Asset missing (partial checkout / spec regression): run the
            # script as-is and let frida report the familiar ReferenceError.
            return source
        return _PREAMBLE_CACHE + "\n" + source

    def load_script(
        self, session: Any, source: str, on_message: Callable[[Any, Any], None] | None = None
    ) -> Any:
        source = self._with_java_bridge(source)
        try:
            script = session.create_script(source, runtime="v8")
        except (TypeError, ValueError):
            script = session.create_script(source)
        # Attach the message handler before load: scripts that send() during
        # load would otherwise emit into the void.
        if on_message is not None:
            script.on("message", on_message)
        script.load()
        return script
