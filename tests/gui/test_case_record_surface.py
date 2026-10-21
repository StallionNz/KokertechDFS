"""The GUI must show the audit-trail verdict it already computes.

``read_auth_records`` has always returned ``status`` and ``broken_at``; no widget in
the desktop app read either, so an examiner working in the GUI could not see that the
authorisation trail was broken or where (scan F-11).

The read streams and re-hashes the whole trail, so it runs on a worker thread
(``kokertechdfs/ui/record_verifier.py``): inline, a case switch froze the window
for 106 ms on a 5,000-record trail (track 2, recorded limitation).
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from dfs.core.case import create_case_workspace
from kokertechdfs.auth_log import AuthLogRead, append_auth_record
from kokertechdfs.ui.case_context_dialog import ActiveCase
from kokertechdfs.ui.main_window import MainWindow
from kokertechdfs.ui.status_bar import StatusBar

pytestmark = pytest.mark.gui

_CHECKING = "record checking…"


def _process_until(qapp, predicate: Callable[[], bool], *, timeout_ms: int = 5000) -> None:
    """Spin the event loop until *predicate* holds, or fail saying it never did."""
    deadline = time.monotonic() + timeout_ms / 1000
    while time.monotonic() < deadline:
        qapp.processEvents()
        if predicate():
            return
        time.sleep(0.005)
    raise AssertionError(f"condition not reached within {timeout_ms} ms")


def _settle(qapp, seconds: float) -> None:
    """Spin the event loop for *seconds* so late worker answers can arrive."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.005)


def _active_case(tmp_path: Path, *, case_id: str = "CASE-RECORD") -> ActiveCase:
    case_dir = create_case_workspace(
        case_dir=tmp_path / case_id.lower(),
        case_id=case_id,
        examiner="examiner@example.com",
        title="Record case",
    )
    return ActiveCase(case_id, "Record case", case_dir)


def _window(active_case: ActiveCase | None = None) -> MainWindow:
    return MainWindow(
        catalog={"modules": []},
        active_case=active_case,
        case_persistor=lambda _value: None,
    )


def _label(window: MainWindow) -> str:
    return window.get_status_bar()._record_label.text()


def _break_the_trail(case_dir: Path) -> None:
    """Rewrite the first record's action so its hash no longer matches."""
    path = case_dir / "logs" / "auth.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    record = json.loads(lines[0])
    record["action_id"] = "something.else"
    lines[0] = json.dumps(record, default=str)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_the_status_bar_names_the_record_and_where_it_broke(qapp) -> None:
    bar = StatusBar()
    try:
        bar.update_case_record("failed", 2)

        assert bar._record_label.text() == "record failed at #3"
        assert "Case record" in bar._record_label.accessibleName()
        assert "failed at #3" in bar._record_label.accessibleName()
    finally:
        bar.deleteLater()


def test_a_verified_trail_reads_as_ok(qapp) -> None:
    bar = StatusBar()
    try:
        bar.update_case_record("ok")

        assert bar._record_label.text() == "record ok"
    finally:
        bar.deleteLater()


def test_no_case_clears_the_record_label(qapp) -> None:
    bar = StatusBar()
    try:
        bar.update_case_record("ok")
        bar.update_case_record(None)

        assert bar._record_label.text() == ""
        assert bar._record_label.accessibleName() == "Case record: no case"
    finally:
        bar.deleteLater()


def test_a_pending_verdict_says_checking(qapp) -> None:
    bar = StatusBar()
    try:
        bar.update_case_record("checking")

        assert bar._record_label.text() == _CHECKING
        assert bar._record_label.accessibleName() == f"Case record: {_CHECKING}"
    finally:
        bar.deleteLater()


def test_an_active_case_with_a_broken_trail_is_visible(tmp_path: Path, qapp) -> None:
    active = _active_case(tmp_path)
    append_auth_record("exploit.adb_tcp.connect", case_dir=active.case_dir)
    _break_the_trail(active.case_dir)

    window = _window(active)
    try:
        _process_until(qapp, lambda: _label(window).startswith("record failed"))
        text = _label(window)
        assert text.startswith("record failed"), text
        assert "#1" in text
    finally:
        window.close()


def test_an_active_case_with_an_intact_trail_reads_ok(tmp_path: Path, qapp) -> None:
    active = _active_case(tmp_path)
    append_auth_record("exploit.adb_tcp.connect", case_dir=active.case_dir)

    window = _window(active)
    try:
        _process_until(qapp, lambda: _label(window) == "record ok")
    finally:
        window.close()


def test_the_verdict_is_read_off_the_ui_thread(
    tmp_path: Path, qapp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The whole trail is read on a worker thread, never on the event loop."""
    active = _active_case(tmp_path)
    seen: list[int] = []

    def recording_reader(*, case_dir: Path, **_: object) -> AuthLogRead:
        seen.append(threading.get_ident())
        return AuthLogRead(status="ok", path=Path(case_dir) / "logs" / "auth.jsonl")

    monkeypatch.setattr("kokertechdfs.auth_log.read_auth_records", recording_reader)

    window = _window(active)
    try:
        _process_until(qapp, lambda: _label(window) == "record ok")
        assert seen, "the verdict was never read"
        assert seen[0] != threading.get_ident()
    finally:
        window.close()


def test_switching_into_a_case_does_not_wait_for_the_read(
    tmp_path: Path, qapp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A slow trail must not block the switch; the label says it is checking."""
    active = _active_case(tmp_path)

    def slow_reader(*, case_dir: Path, **_: object) -> AuthLogRead:
        time.sleep(0.4)
        return AuthLogRead(status="ok", path=Path(case_dir) / "logs" / "auth.jsonl")

    monkeypatch.setattr("kokertechdfs.auth_log.read_auth_records", slow_reader)

    window = _window()
    try:
        started = time.monotonic()
        window.restore_active_case(active)
        elapsed = time.monotonic() - started

        assert elapsed < 0.15, f"the switch blocked for {elapsed * 1000:.0f} ms"
        assert _label(window) == _CHECKING
        _process_until(qapp, lambda: _label(window) == "record ok", timeout_ms=5000)
    finally:
        window.close()


def test_a_verdict_for_the_previous_case_is_dropped(
    tmp_path: Path, qapp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The slow answer about case A must not paint over case B's verdict."""
    first = _active_case(tmp_path, case_id="CASE-A")
    second = _active_case(tmp_path, case_id="CASE-B")

    def keyed_reader(*, case_dir: Path, **_: object) -> AuthLogRead:
        if Path(case_dir).name == "case-a":
            time.sleep(0.35)
            return AuthLogRead(status="failed", broken_at=0, path=Path(case_dir))
        return AuthLogRead(status="ok", path=Path(case_dir))

    monkeypatch.setattr("kokertechdfs.auth_log.read_auth_records", keyed_reader)

    window = _window(first)
    try:
        window.restore_active_case(second)
        _process_until(qapp, lambda: _label(window) == "record ok")
        # Let case A's late answer arrive; it must be discarded on generation.
        _settle(qapp, 0.5)

        assert _label(window) == "record ok"
    finally:
        window.close()
