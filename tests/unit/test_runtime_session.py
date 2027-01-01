"""Bounded runtime-session tests."""

from __future__ import annotations

import signal
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from dfs.core.case import create_case_workspace, load_case_manifest
from dfs_headless_cli import runtime


class _Script:
    def on(self, _event: str, _handler) -> None:
        return None


class _Manager:
    def __init__(self, device_id=None) -> None:
        self.device_id = device_id

    def spawn_and_attach(self, app_id: str):
        return SimpleNamespace(pid=42, app_id=app_id), object(), None

    def load_script(self, _session, _source: str, on_message=None):
        return _Script()


def test_runtime_session_stop_event_finalizes_case_artifacts(tmp_path: Path, monkeypatch) -> None:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-RUNTIME", examiner="Examiner", title="Runtime"
    )
    monkeypatch.setattr(runtime, "FridaManager", _Manager)
    stop_event = threading.Event()
    stop_event.set()

    runtime._run_runtime_session(
        app_id="com.example.app",
        session_kind="hook",
        source_command="runtime hook",
        script_source="send('ok')",
        device_id="SER-1",
        case_dir=case_dir,
        stop_event=stop_event,
    )

    categories = {artifact.category for artifact in load_case_manifest(case_dir).artifacts}
    assert {"runtime-script", "runtime-session-log", "runtime-session"} <= categories


@pytest.mark.skipif(not hasattr(signal, "SIGBREAK"), reason="SIGBREAK is Windows-only")
def test_runtime_session_sigbreak_finalizes_and_restores(tmp_path: Path, monkeypatch) -> None:
    """Ctrl+Break (SIGBREAK) must take the graceful path, not kill the process.

    On Windows, SIGBREAK has no Python handler by default, so the OS hard-terminated
    the session (0xC000013A) and the finally block never registered artifacts.
    The session loop installs its own handler; this test raises the same signal
    from a timer and asserts the session record still lands with status
    "interrupted" — plus that the previous disposition is restored.
    """
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-SIGBREAK", examiner="Examiner", title="Runtime"
    )
    monkeypatch.setattr(runtime, "FridaManager", _Manager)

    original = signal.getsignal(signal.SIGBREAK)

    def _deliver() -> None:
        # Wait until the engine has actually installed its handler: a fixed
        # delay races case registration on a slow runner, and a SIGBREAK
        # delivered before installation takes the default disposition and
        # kills the whole test process instead of this session.
        for _ in range(500):
            handler = signal.getsignal(signal.SIGBREAK)
            if handler is not original and callable(handler):
                # Deliver to the installed handler rather than
                # raise_signal: on Windows that sends CTRL_BREAK_EVENT to
                # the process group, which a CI runner without a console
                # cannot deliver, so the session would hang to the timeout.
                # The handler is the unit under test either way.
                handler(signal.SIGBREAK, None)
                return
            threading.Event().wait(0.01)

    timer = threading.Timer(0.05, _deliver)
    timer.start()
    try:
        runtime._run_runtime_session(
            app_id="com.example.app",
            session_kind="hook",
            source_command="runtime hook",
            script_source="send('ok')",
            device_id=None,
            case_dir=case_dir,
        )
    finally:
        timer.join()
        assert signal.getsignal(signal.SIGBREAK) is original, "SIGBREAK disposition not restored"

    session_files = list((case_dir / "derived").glob("runtime_hook_*_session.json"))
    assert session_files, "session record missing after SIGBREAK"
    payload = session_files[0].read_text(encoding="utf-8")
    assert '"status": "interrupted"' in payload
