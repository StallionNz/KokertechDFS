"""Focused coverage for Wi-Fi handshake capture paths."""

from __future__ import annotations

import pathlib
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from dfs.modules.exploitation.wifi.handshake import (
    HandshakeCapture,
    HandshakeCheck,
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


def test_capture_dry_run(tmp_path: pathlib.Path) -> None:
    """Dry-run capture returns a complete simulated handshake."""
    result = HandshakeCapture().capture(
        "aa:bb:cc:dd:ee:ff", "wlan0mon", output_dir=str(tmp_path), dry_run=True
    )
    assert result.success is True
    assert result.state == HandshakeState.HANDSHAKE_CAPTURED
    assert result.handshake is not None
    assert result.metadata["dry_run"] is True


def test_capture_success_stops_process(tmp_path: pathlib.Path) -> None:
    """Capture detects a handshake and always stops its process."""
    capture = HandshakeCapture()
    process = MagicMock()
    found = (HandshakeCheck.FOUND, pathlib.Path("capture_aabbccddeeff-01.cap"))
    with (
        patch.object(capture, "_start_capture", return_value=HandshakeResult(success=True)),
        patch.object(capture, "_check_capture_prefix", return_value=found),
        patch.object(capture, "_stop_capture") as stop,
        patch("dfs.modules.exploitation.wifi.handshake.time.sleep"),
    ):
        result = capture.capture(
            "aa:bb:cc:dd:ee:ff", "wlan0mon", output_dir=str(tmp_path), timeout_s=1
        )
    assert result.success is True
    assert result.state == HandshakeState.HANDSHAKE_CAPTURED
    assert result.handshake is not None
    stop.assert_called_once()
    assert process is not None


def test_capture_timeout_and_start_failure(tmp_path: pathlib.Path) -> None:
    """Capture reports timeout and returns early when startup fails."""
    capture = HandshakeCapture()
    with (
        patch.object(capture, "_start_capture", return_value=HandshakeResult(success=True)),
        patch.object(
            capture, "_check_handshake", side_effect=lambda _path: HandshakeCheck.NOT_FOUND
        ),
        patch(
            "dfs.modules.exploitation.wifi.handshake.time",
            SimpleNamespace(
                time=MagicMock(side_effect=[0.0, 2.0, 2.0]),
                sleep=MagicMock(),
            ),
        ),
    ):
        result = capture.capture(
            "aa:bb:cc:dd:ee:ff", "wlan0mon", output_dir=str(tmp_path), timeout_s=1
        )
    assert result.state == HandshakeState.TIMEOUT
    assert result.error == "Handshake capture timeout"

    with patch.object(
        capture, "_start_capture", return_value=HandshakeResult(error="cannot start")
    ):
        failed = capture.capture("aa:bb:cc:dd:ee:ff", "wlan0mon", output_dir=str(tmp_path))
    assert failed.success is False
    assert failed.error == "cannot start"


def test_deauth_capture_success_and_no_handshake(tmp_path: pathlib.Path) -> None:
    """Deauthentication capture covers success and missing-handshake paths."""
    capture = HandshakeCapture()
    started = HandshakeResult(success=True)
    found = (HandshakeCheck.FOUND, pathlib.Path("capture_aabbccddeeff-01.cap"))
    with (
        patch.object(capture, "_start_capture", return_value=started),
        patch.object(capture, "_send_deauth", return_value=True),
        patch.object(capture, "_check_capture_prefix", return_value=found),
        patch.object(capture, "_stop_capture"),
        patch("dfs.modules.exploitation.wifi.handshake.time.sleep"),
    ):
        success = capture.deauth_capture(
            "aa:bb:cc:dd:ee:ff", target_mac="11:22:33:44:55:66", output_dir=str(tmp_path)
        )
    assert success.success is True
    assert success.state == HandshakeState.HANDSHAKE_CAPTURED

    with (
        patch.object(capture, "_start_capture", return_value=HandshakeResult(success=True)),
        patch.object(capture, "_send_deauth", return_value=False),
        patch.object(
            capture,
            "_check_capture_prefix",
            return_value=(HandshakeCheck.NOT_FOUND, None),
        ),
        patch.object(capture, "_stop_capture"),
        patch("dfs.modules.exploitation.wifi.handshake.time.sleep"),
    ):
        missing = capture.deauth_capture("aa:bb:cc:dd:ee:ff", output_dir=str(tmp_path))
    assert missing.success is False
    assert missing.state == HandshakeState.FAILED
    assert missing.error == "Handshake not captured after deauth"


def test_deauth_capture_records_the_essid_it_was_given(tmp_path: pathlib.Path) -> None:
    """The deauth path records the caller's name, and ``None`` when there is none.

    It accepted ``essid`` and then wrote the constant "Target Network" into the
    case record: the same misattribution fixed on the other capture path, left in
    place here.
    """
    capture = HandshakeCapture()
    found = (HandshakeCheck.FOUND, pathlib.Path("capture_aabbccddeeff-01.cap"))

    with (
        # A fresh result per call: the method mutates what ``_start_capture``
        # returns, so one shared instance would make both calls one object.
        patch.object(
            capture,
            "_start_capture",
            side_effect=lambda *_a, **_k: HandshakeResult(success=True),
        ),
        patch.object(capture, "_send_deauth", return_value=True),
        patch.object(capture, "_check_capture_prefix", return_value=found),
        patch.object(capture, "_stop_capture"),
        patch("dfs.modules.exploitation.wifi.handshake.time.sleep"),
    ):
        named = capture.deauth_capture(
            "aa:bb:cc:dd:ee:ff", output_dir=str(tmp_path), essid="CorpWiFi"
        )
        unnamed = capture.deauth_capture("aa:bb:cc:dd:ee:ff", output_dir=str(tmp_path))

    assert named.handshake is not None
    assert named.handshake.essid == "CorpWiFi"
    assert unnamed.handshake is not None
    assert unnamed.handshake.essid is None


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
        assert capture._check_handshake("capture.cap") is HandshakeCheck.FOUND

    with patch(
        "dfs.modules.exploitation.wifi.handshake.subprocess.run",
        return_value=MagicMock(returncode=1),
    ):
        assert capture._send_deauth("aa:bb:cc:dd:ee:ff", None, "wlan0mon") is False
        assert capture._check_handshake("capture.cap") is HandshakeCheck.NOT_FOUND

    assert capture._send_deauth("aa:bb:cc:dd:ee:ff", "11:22:33:44:55:66", "wlan0mon") is False


def test_capture_checks_the_file_airodump_actually_wrote(tmp_path: pathlib.Path) -> None:
    """airodump-ng writes ``<prefix>-01.cap``; the check must look there.

    The capture was verified as ``<prefix>.cap`` — a name airodump-ng never
    creates — so a real handshake could not be recognised however long it waited.
    """
    capture = HandshakeCapture()
    checked: list[str] = []

    def start(_bssid: str, _interface: str, _channel: int, output_file: str) -> HandshakeResult:
        pathlib.Path(f"{output_file}-01.cap").write_bytes(b"pcap")
        return HandshakeResult(success=True)

    def check(path: str) -> HandshakeCheck:
        checked.append(path)
        return HandshakeCheck.FOUND

    with (
        patch.object(capture, "_start_capture", side_effect=start),
        patch.object(capture, "_check_handshake", side_effect=check),
        patch.object(capture, "_stop_capture"),
        patch("dfs.modules.exploitation.wifi.handshake.time.sleep"),
    ):
        result = capture.capture(
            "aa:bb:cc:dd:ee:ff", "wlan0mon", output_dir=str(tmp_path), timeout_s=1
        )

    # Compare by name: the prefix is built with a forward slash, while Path.glob
    # normalises to the platform separator on Windows.
    assert len(checked) == 1, checked
    assert pathlib.Path(checked[0]).name == "capture_aabbccddeeff-01.cap"
    assert result.success is True
    assert result.handshake is not None
    assert result.handshake.handshake_file == checked[0]


def test_deauth_capture_checks_the_rotated_capture_file(tmp_path: pathlib.Path) -> None:
    """A rotated ``-02.cap`` is found as well, not only the first file."""
    capture = HandshakeCapture()
    checked: list[str] = []

    def start(_bssid: str, _interface: str, _channel: int, output_file: str) -> HandshakeResult:
        pathlib.Path(f"{output_file}-02.cap").write_bytes(b"pcap")
        return HandshakeResult(success=True)

    def check(path: str) -> HandshakeCheck:
        checked.append(path)
        return HandshakeCheck.FOUND

    with (
        patch.object(capture, "_start_capture", side_effect=start),
        patch.object(capture, "_send_deauth", return_value=True),
        patch.object(capture, "_check_handshake", side_effect=check),
        patch.object(capture, "_stop_capture"),
        patch("dfs.modules.exploitation.wifi.handshake.time.sleep"),
    ):
        result = capture.deauth_capture("aa:bb:cc:dd:ee:ff", output_dir=str(tmp_path), timeout_s=1)

    assert checked and checked[0].endswith("-02.cap"), checked
    assert result.success is True
    assert result.handshake is not None
    assert result.handshake.handshake_file.endswith("-02.cap")


def test_no_capture_file_yet_is_not_a_failed_check() -> None:
    """airodump writes its file on the first packet, so absence is not failure."""
    capture = HandshakeCapture()

    with (
        patch("dfs.modules.exploitation.wifi.handshake._capture_artifacts", return_value=[]),
        patch.object(capture, "_check_handshake") as check,
    ):
        outcome = capture._check_capture_prefix("capture_prefix")

    assert outcome == (HandshakeCheck.NOT_FOUND, None)
    check.assert_not_called()


def test_a_missing_tshark_is_not_reported_as_a_capture_timeout(tmp_path: pathlib.Path) -> None:
    """A check that never ran must not read as "no handshake in the capture".

    With no tshark on the box, the old code slept the full 120 s timeout (twice
    per deauth run) and then said the handshake was not captured — asserting the
    evidence was absent when the ability to look for it was.
    """
    capture = HandshakeCapture()
    sleeps: list[float] = []

    with (
        patch.object(capture, "_start_capture", return_value=HandshakeResult(success=True)),
        patch.object(capture, "_stop_capture"),
        patch(
            "dfs.modules.exploitation.wifi.handshake._capture_artifacts",
            return_value=[pathlib.Path("capture_aabbccddeeff-01.cap")],
        ),
        patch(
            "dfs.modules.exploitation.wifi.handshake.subprocess.run",
            side_effect=FileNotFoundError("tshark"),
        ),
        patch(
            "dfs.modules.exploitation.wifi.handshake.time.sleep",
            side_effect=lambda seconds: sleeps.append(seconds),
        ),
    ):
        result = capture.capture(
            "aa:bb:cc:dd:ee:ff", "wlan0mon", output_dir=str(tmp_path), timeout_s=120.0
        )
        assert capture._check_handshake("capture.cap") is HandshakeCheck.CANNOT_CHECK

    assert result.error is not None and "tshark" in result.error
    assert result.state == HandshakeState.FAILED
    assert result.state != HandshakeState.TIMEOUT
    assert len(sleeps) <= 1, f"waited {len(sleeps)} times for a check that never ran"


def test_capture_refuses_to_run_without_a_destination() -> None:
    """A capture is evidence, so the API cannot pick a destination for itself.

    ``output_dir`` defaulted to ``tempfile.gettempdir()``, which put the ``.cap``
    worth cracking — the artifact the whole command exists to produce — outside
    the case, outside its hashes and outside the bundle a second examiner gets.
    """
    capture = HandshakeCapture()
    untyped_capture: Any = capture.capture
    untyped_deauth: Any = capture.deauth_capture

    with pytest.raises(TypeError):
        untyped_capture("aa:bb:cc:dd:ee:ff", "wlan0mon", dry_run=True)
    with pytest.raises(TypeError):
        untyped_deauth("aa:bb:cc:dd:ee:ff", dry_run=True)


def test_a_simulated_capture_reports_the_destination_it_was_given(
    tmp_path: pathlib.Path,
) -> None:
    """A dry run must not invent a path in the system temp directory either.

    The simulation used to answer ``<temp>/capture.cap`` — a file nothing writes.
    """
    capture = HandshakeCapture()

    result = capture.capture(
        "aa:bb:cc:dd:ee:ff", "wlan0mon", output_dir=str(tmp_path), dry_run=True
    )
    simulated = capture.deauth_capture("aa:bb:cc:dd:ee:ff", output_dir=str(tmp_path), dry_run=True)

    assert result.handshake is not None
    assert result.handshake.handshake_file.startswith(str(tmp_path))
    assert simulated.handshake is not None
    assert simulated.handshake.handshake_file.startswith(str(tmp_path))


def test_a_capture_records_only_the_essid_it_was_given(tmp_path: pathlib.Path) -> None:
    """A capture must not report a network name it never observed.

    ``HandshakeInfo(..., essid="Target Network")`` filled the field with a
    constant, so a capture from ``CorpWiFi`` was recorded as a name that belongs
    to no network — an observation the tool never made, in the case record.
    """
    capture = HandshakeCapture()
    found = (HandshakeCheck.FOUND, pathlib.Path("capture_aabbccddeeff-01.cap"))

    def run(**kwargs: Any) -> HandshakeResult:
        with (
            patch.object(capture, "_start_capture", return_value=HandshakeResult(success=True)),
            patch.object(capture, "_check_capture_prefix", return_value=found),
            patch.object(capture, "_stop_capture"),
            patch("dfs.modules.exploitation.wifi.handshake.time.sleep"),
        ):
            return capture.capture(
                "aa:bb:cc:dd:ee:ff", "wlan0mon", output_dir=str(tmp_path), timeout_s=1, **kwargs
            )

    anonymous = run()
    named = run(essid="CorpWiFi")

    assert anonymous.handshake is not None
    assert anonymous.handshake.essid is None
    assert anonymous.to_dict()["handshake"]["essid"] is None
    assert named.handshake is not None
    assert named.handshake.essid == "CorpWiFi"


def test_a_simulated_capture_does_not_invent_a_network_name(tmp_path: pathlib.Path) -> None:
    """The dry-run paths carried the same literal, so the simulation did too."""
    capture = HandshakeCapture()

    simulated = capture.capture(
        "aa:bb:cc:dd:ee:ff", "wlan0mon", output_dir=str(tmp_path), dry_run=True
    )
    deauth_simulated = capture.deauth_capture(
        "aa:bb:cc:dd:ee:ff", output_dir=str(tmp_path), dry_run=True
    )

    assert simulated.handshake is not None
    assert simulated.handshake.essid is None
    assert deauth_simulated.handshake is not None
    assert deauth_simulated.handshake.essid is None
