"""A confirm-gated action that leaves no authorization record must say so.

The record written to ``<case>/logs/auth.jsonl`` is the evidence that a
high-risk action was authorized. The write was ``except Exception: pass``, so a
read-only case directory, a full disk or a locked log produced a normal-looking
"Completed" result and a bundle with no record — the absence being
indistinguishable from an action that never happened.
"""

from __future__ import annotations

import pathlib

import pytest

from kokertechdfs.ui.module_window import ModuleWindow

pytestmark = pytest.mark.gui

_MODULE = {"id": "exploit", "label": "Exploit", "actions": []}
_ACTION_ID = "exploit.adb_tcp.connect"


def _window(tmp_path: pathlib.Path) -> ModuleWindow:
    """A module window bound to a real (temporary) case directory."""
    return ModuleWindow(
        _MODULE,
        lambda action_id, params: {"ok": True},
        case_id="CASE-AUTH",
        case_dir=str(tmp_path),
    )


def test_a_failed_authorization_write_is_reported_and_carried_in_the_result(
    qapp, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    window = _window(tmp_path)
    try:
        window._current_action = {"confirm": True}

        def _refuse(**_kwargs: object) -> pathlib.Path:
            raise OSError("read-only file system")

        monkeypatch.setattr("kokertechdfs.auth_log.append_auth_record", _refuse)
        window._on_result(_ACTION_ID, {"ok": True})

        record = window.last_result["authorization_record"]
        assert record["ok"] is False
        assert "read-only file system" in record["error"]
        expected_path = tmp_path / "logs" / "auth.jsonl"
        assert record["path"] == str(expected_path)

        # The operator is told: log line and banner both name the missing record.
        log_text = window.result_view.log_stream.toPlainText()
        assert "AUTHORIZATION RECORD NOT WRITTEN" in log_text
        assert str(expected_path) in log_text
        assert "Authorization record not written" in window.result_view.banner.text()

        # The action result itself is untouched — reporting does not fail it.
        assert window.last_result["ok"] is True
    finally:
        window.close()


def test_a_written_record_is_carried_in_the_result_with_its_path(
    qapp, tmp_path: pathlib.Path
) -> None:
    window = _window(tmp_path)
    try:
        window._current_action = {"confirm": True}
        window._on_result(_ACTION_ID, {"ok": True})

        record = window.last_result["authorization_record"]
        assert record["ok"] is True
        written = pathlib.Path(record["path"])
        assert written == tmp_path / "logs" / "auth.jsonl"
        assert written.is_file()
    finally:
        window.close()


def test_the_record_names_the_action_that_ran_not_the_selection(
    qapp, tmp_path: pathlib.Path
) -> None:
    """Switching selection mid-run must not drop a gated action's record."""
    window = _window(tmp_path)
    try:
        # The dispatched action is confirm-gated; the selection has since moved
        # to a non-confirm action, which used to suppress the record entirely.
        window._running_action = {"id": _ACTION_ID, "confirm": True}
        window._current_action = {"id": "device.info", "confirm": False}

        window._on_result(_ACTION_ID, {"ok": True})

        record = window.last_result["authorization_record"]
        assert record["ok"] is True
        assert pathlib.Path(record["path"]).is_file()
        assert window._running_action is None
    finally:
        window.close()


def test_a_non_confirm_action_writes_no_record(qapp, tmp_path: pathlib.Path) -> None:
    window = _window(tmp_path)
    try:
        window._current_action = {"confirm": False}
        window._on_result(_ACTION_ID, {"ok": True})

        assert "authorization_record" not in window.last_result
        assert not (tmp_path / "logs" / "auth.jsonl").exists()
    finally:
        window.close()
