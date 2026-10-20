"""Focused coverage for Wi-Fi handshake capture paths."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from dfs.modules.exploitation.wifi.handshake import (
    HandshakeCapture,
    HandshakeInfo,
    HandshakeResult,
    HandshakeState,
)


def test_handshake_models_serialize() -> None:
    """Handshake model serialization preserves nested values."""
    info = HandshakeInfo("aa:bb:cc:dd:ee:ff", "Network", "capture.cap", has_complete=True)
    result = HandshakeResult(success=True, state=HandshakeState.HANDSHAKE_CAPTURED, handshake=info)
    assert result.to_dict()["handshake"]["has_complete"] is True
    assert result.to_dict()["state"] == "handshake_captured"


def test_capture_dry_run() -> None:
    """Dry-run capture returns a complete simulated handshake."""
    result = HandshakeCapture().capture("aa:bb:cc:dd:ee:ff", "wlan0mon", dry_run=True)
    assert result.success is True
    assert result.state == HandshakeState.HANDSHAKE_CAPTURED
    assert result.handshake is not None
    assert result.metadata["dry_run"] is True


def test_capture_success_stops_process() -> None:
    """Capture detects a handshake and always stops its process."""
    capture = HandshakeCapture()
    process = MagicMock()
    with (
        patch.object(capture, "_start_capture", return_value=HandshakeResult(success=True)),
        patch.object(capture, "_check_handshake", return_value=True),
        patch.object(capture, "_stop_capture") as stop,
        patch("dfs.modules.exploitation.wifi.handshake.time.sleep"),
    ):
        result = capture.capture("aa:bb:cc:dd:ee:ff", "wlan0mon", timeout_s=1)
    assert result.success is True
    assert result.state == HandshakeState.HANDSHAKE_CAPTURED
    assert result.handshake is not None
    stop.assert_called_once()
    assert process is not None


def test_capture_timeout_and_start_failure() -> None:
    """Capture reports timeout and returns early when startup fails."""
    capture = HandshakeCapture()
    with (
        patch.object(capture, "_start_capture", return_value=HandshakeResult(success=True)),
        patch.object(capture, "_check_handshake", side_effect=lambda _path: False),
        patch(
            "dfs.modules.exploitation.wifi.handshake.time",
            SimpleNamespace(
                time=MagicMock(side_effect=[0.0, 2.0, 2.0]),
                sleep=MagicMock(),
            ),
        ),
    ):
        result = capture.capture("aa:bb:cc:dd:ee:ff", "wlan0mon", timeout_s=1)
    assert result.state == HandshakeState.TIMEOUT
    assert result.error == "Handshake capture timeout"

    with patch.object(
        capture, "_start_capture", return_value=HandshakeResult(error="cannot start")
    ):
        failed = capture.capture("aa:bb:cc:dd:ee:ff", "wlan0mon")
    assert failed.success is False
    assert failed.error == "cannot start"


def test_deauth_capture_success_and_no_handshake() -> None:
    """Deauthentication capture covers success and missing-handshake paths."""
    capture = HandshakeCapture()
    started = HandshakeResult(success=True)
    with (
        patch.object(capture, "_start_capture", return_value=started),
        patch.object(capture, "_send_deauth", return_value=True),
        patch.object(capture, "_check_handshake", return_value=True),
        patch.object(capture, "_stop_capture"),
        patch("dfs.modules.exploitation.wifi.handshake.time.sleep"),
    ):
        success = capture.deauth_capture("aa:bb:cc:dd:ee:ff", target_mac="11:22:33:44:55:66")
    assert success.success is True
    assert success.state == HandshakeState.HANDSHAKE_CAPTURED

    with (
        patch.object(capture, "_start_capture", return_value=HandshakeResult(success=True)),
        patch.object(capture, "_send_deauth", return_value=False),
        patch.object(capture, "_check_handshake", return_value=False),
        patch.object(capture, "_stop_capture"),
        patch("dfs.modules.exploitation.wifi.handshake.time.sleep"),
    ):
        missing = capture.deauth_capture("aa:bb:cc:dd:ee:ff")
    assert missing.success is False
    assert missing.state == HandshakeState.FAILED
    assert missing.error == "Handshake not captured after deauth"


def test_capture_helpers_and_process_cleanup() -> None:
    """Capture helpers cover command outcomes and cleanup fallbacks."""
    capture = HandshakeCapture()
    process = MagicMock()
    capture._capture_process = process
    capture._stop_capture()
    process.terminate.assert_called_once()
    process.wait.assert_called_once()

    with patch(
        "dfs.modules.exploitation.wifi.handshake.subprocess.Popen", side_effect=OSError("missing")
    ):
        started = capture._start_capture("aa:bb:cc:dd:ee:ff", "wlan0mon", 6, "out")
    assert started.success is False
    assert started.error == "missing"

    with patch(
        "dfs.modules.exploitation.wifi.handshake.subprocess.run",
        return_value=MagicMock(returncode=0, stdout="handshake detected"),
    ):
        assert capture._check_handshake("capture.cap") is True

    with patch(
        "dfs.modules.exploitation.wifi.handshake.subprocess.run",
        return_value=MagicMock(returncode=1),
    ):
        assert capture._send_deauth("aa:bb:cc:dd:ee:ff", None, "wlan0mon") is False
        assert capture._check_handshake("capture.cap") is False

    assert capture._send_deauth("aa:bb:cc:dd:ee:ff", "11:22:33:44:55:66", "wlan0mon") is False
