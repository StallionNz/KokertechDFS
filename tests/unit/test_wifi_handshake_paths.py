"""Focused coverage for Wi-Fi handshake capture paths."""

from __future__ import annotations

import pathlib
import shutil
import struct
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


class _SteppingClock:
    """A ``time`` module stand-in whose sleep advances its own clock.

    The deauth path waits in intervals, so a test that only stubs ``sleep``
    would spin until the real deadline; this makes the whole window elapse in
    simulated time and lets a test count what happened inside it.
    """

    def __init__(self, step_s: float = 5.0) -> None:
        self.now = 0.0
        self.step_s = step_s

    def time(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += min(seconds, self.step_s)


def test_deauth_capture_uses_its_timeout_window(tmp_path: pathlib.Path) -> None:
    """A caller that asks for a longer window gets one.

    ``deauth_capture(timeout_s=60)`` slept 15 s, looked once and returned, so the
    parameter only changed the argument: a caller asking for twice the window got
    the same single look and the same \"not captured\" answer.
    """
    capture = HandshakeCapture()
    clock = _SteppingClock()
    checks = 0

    def check(_path: str) -> tuple[HandshakeCheck, pathlib.Path | None]:
        nonlocal checks
        checks += 1
        return HandshakeCheck.NOT_FOUND, None

    with (
        patch.object(capture, "_start_capture", return_value=HandshakeResult(success=True)),
        patch.object(capture, "_send_deauth", return_value=True) as deauth,
        patch.object(capture, "_check_capture_prefix", side_effect=check),
        patch.object(capture, "_stop_capture"),
        patch("dfs.modules.exploitation.wifi.handshake.time", clock),
    ):
        result = capture.deauth_capture(
            "aa:bb:cc:dd:ee:ff", output_dir=str(tmp_path), timeout_s=60.0
        )

    assert checks > 1, f"looked at the capture {checks} time(s) in a 60 s window"
    assert clock.now >= 60.0, f"stopped after {clock.now:.0f} s of its 60 s window"
    assert deauth.call_count == 1, "the forced handshake is one action, not one per look"
    assert result.success is False
    assert result.state == HandshakeState.FAILED
    assert result.error == "Handshake not captured after deauth"


def test_deauth_capture_refuses_a_non_positive_window(tmp_path: pathlib.Path) -> None:
    """A zero-second window would report a deauthentication that never ran.

    The loop breaks before the forced handshake, so the result used to say
    "Handshake not captured after deauth" for a deauth that was never sent.
    """
    capture = HandshakeCapture()

    with patch.object(capture, "_start_capture") as start:
        for window in (0.0, -1.0):
            with pytest.raises(ValueError, match="timeout_s must be positive"):
                capture.deauth_capture(
                    "aa:bb:cc:dd:ee:ff", output_dir=str(tmp_path), timeout_s=window
                )

    start.assert_not_called()


def test_deauth_capture_stops_waiting_when_the_check_cannot_run(
    tmp_path: pathlib.Path,
) -> None:
    """No tshark is a verdict, not a reason to sit out the whole window."""
    capture = HandshakeCapture()
    clock = _SteppingClock()

    with (
        patch.object(capture, "_start_capture", return_value=HandshakeResult(success=True)),
        patch.object(capture, "_send_deauth", return_value=True),
        patch.object(
            capture, "_check_capture_prefix", return_value=(HandshakeCheck.CANNOT_CHECK, None)
        ),
        patch.object(capture, "_stop_capture"),
        patch("dfs.modules.exploitation.wifi.handshake.time", clock),
    ):
        result = capture.deauth_capture(
            "aa:bb:cc:dd:ee:ff", output_dir=str(tmp_path), timeout_s=120.0
        )

    assert clock.now < 120.0, f"waited {clock.now:.0f} s for a check that could not run"
    assert result.state == HandshakeState.FAILED
    assert result.error is not None and "tshark" in result.error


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
    assert success.metadata.get("deauth_sent") is True

    with (
        patch.object(capture, "_start_capture", return_value=HandshakeResult(success=True)),
        patch.object(capture, "_send_deauth", return_value=False),
        patch.object(
            capture,
            "_check_capture_prefix",
            return_value=(HandshakeCheck.NOT_FOUND, None),
        ),
        patch.object(capture, "_stop_capture"),
        patch("dfs.modules.exploitation.wifi.handshake.time", _SteppingClock()),
    ):
        missing = capture.deauth_capture("aa:bb:cc:dd:ee:ff", output_dir=str(tmp_path))
    assert missing.success is False
    assert missing.state == HandshakeState.FAILED
    # The sender answered False, so no deauthentication was sent. Describing the
    # result as a capture timeout sent the operator to debug the wrong half.
    assert missing.metadata.get("deauth_sent") is False
    assert "deauthentication was not sent" in (missing.error or "").lower()
    assert "not captured after deauth" not in (missing.error or "")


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


_FIXTURES = pathlib.Path(__file__).resolve().parents[1] / "fixtures" / "wifi"
_HANDSHAKE_CAPTURE = _FIXTURES / "eapol_4way.cap"
_RECORDED_TSHARK_OUTPUT = _FIXTURES / "eapol_4way.tshark-msgnrs.txt"


def test_the_recorded_tshark_output_is_read_as_a_handshake() -> None:
    """The decision comes from tshark's field output, not from its prose.

    The fixture is the real stdout of ``tshark -r eapol_4way.cap -Y "eapol.type
    == 3" -T fields -e wlan_rsna_eapol.keydes.msgnr`` (TShark 4.4.19) for the
    committed capture: the four message numbers of a 4-way handshake. The
    previous predicate looked for the word "handshake" in the summary column,
    which real tshark prints as ``EAPOL 139 Key (Message 1 of 4)`` — so a
    genuine capture was reported as none.
    """
    recorded = _RECORDED_TSHARK_OUTPUT.read_text(encoding="utf-8")
    capture = HandshakeCapture()

    with patch(
        "dfs.modules.exploitation.wifi.handshake.subprocess.run",
        return_value=MagicMock(returncode=0, stdout=recorded),
    ) as run:
        assert capture._check_handshake(str(_HANDSHAKE_CAPTURE)) is HandshakeCheck.FOUND

    query = run.call_args.args[0]
    assert "-T" in query and "fields" in query
    assert "eapol.type == 3" in query
    assert "wlan_rsna_eapol.keydes.msgnr" in query


def test_an_empty_field_output_is_not_a_handshake() -> None:
    """No key frames means tshark read the capture and found nothing."""
    capture = HandshakeCapture()
    with patch(
        "dfs.modules.exploitation.wifi.handshake.subprocess.run",
        return_value=MagicMock(returncode=0, stdout="\n"),
    ):
        assert capture._check_handshake("capture.cap") is HandshakeCheck.NOT_FOUND


def test_messages_2_and_3_are_a_handshake_even_without_1_and_4() -> None:
    """Airodump-ng often joins mid-handshake; the nonce pair is what matters.

    Message 2 carries the station nonce and MIC, message 3 the AP nonce and MIC,
    so those two are enough to test a passphrase offline.
    """
    capture = HandshakeCapture()
    for recorded in ("2\n3\n", "3\n2\n"):
        with patch(
            "dfs.modules.exploitation.wifi.handshake.subprocess.run",
            return_value=MagicMock(returncode=0, stdout=recorded),
        ):
            assert capture._check_handshake("capture.cap") is HandshakeCheck.FOUND


def test_a_partial_exchange_without_message_3_is_not_a_handshake() -> None:
    """Messages 1 and 2 hold no AP nonce, so there is nothing to crack."""
    capture = HandshakeCapture()
    for recorded in ("1\n", "1\n2\n", "2\n4\n"):
        with patch(
            "dfs.modules.exploitation.wifi.handshake.subprocess.run",
            return_value=MagicMock(returncode=0, stdout=recorded),
        ):
            assert capture._check_handshake("capture.cap") is HandshakeCheck.NOT_FOUND


@pytest.mark.skipif(shutil.which("tshark") is None, reason="needs tshark on PATH")
def test_a_real_handshake_capture_is_found(tmp_path: pathlib.Path) -> None:
    """The committed capture, dissected by a real tshark.

    Skipped on a machine without tshark; ``test_the_recorded_tshark_output_is_read
    _as_a_handshake`` pins the same decision on the output this test produced, so
    the rule is covered where the tool is not installed.
    """
    capture = HandshakeCapture()
    assert capture._check_handshake(str(_HANDSHAKE_CAPTURE)) is HandshakeCheck.FOUND

    # airodump-ng writes the file on the first packet, so a file with no packets
    # yet is "nothing captured so far", not a failed check.
    empty = tmp_path / "empty.cap"
    empty.write_bytes(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 105))
    assert capture._check_handshake(str(empty)) is HandshakeCheck.NOT_FOUND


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
        return_value=MagicMock(returncode=0, stdout="1\n2\n3\n4\n"),
    ):
        assert capture._check_handshake("capture.cap") is HandshakeCheck.FOUND

    with patch(
        "dfs.modules.exploitation.wifi.handshake.subprocess.run",
        return_value=MagicMock(returncode=1, stdout="", stderr="tshark: not a capture file"),
    ):
        assert capture._send_deauth("aa:bb:cc:dd:ee:ff", None, "wlan0mon") is False
        # tshark ran and failed: the capture was not inspected, which is not the
        # same answer as "read it and found no handshake".
        assert capture._check_handshake("capture.cap") is HandshakeCheck.CANNOT_CHECK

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
