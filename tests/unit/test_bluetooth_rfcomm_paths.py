"""Deterministic coverage for Bluetooth RFCOMM operations."""

import socket
import subprocess
from unittest.mock import MagicMock, patch

from dfs.modules.exploitation.bluetooth.rfcomm import RFCOMMClient, RFCOMMState

TARGET = "00:11:22:33:44:55"


def test_scan_channels_parses_sdp_and_fallbacks() -> None:
    output = """Service Name: Serial Port Profile
Channel: 1
Service Description: Serial
Provider: Vendor
UUID: 00001101-0000-1000-8000-00805f9b34fb
Service Name: OBEX File Transfer
Channel: invalid
Channel: 10
"""
    client = RFCOMMClient()
    with patch(
        "dfs.modules.exploitation.bluetooth.rfcomm.subprocess.run",
        return_value=MagicMock(stdout=output),
    ):
        channels = client.scan_channels(TARGET)
    assert [channel.channel for channel in channels] == [1, 10]
    assert channels[0].to_dict()["service_name"] == "Serial Port Profile"
    assert client._discovered_channels[TARGET] == channels

    with patch(
        "dfs.modules.exploitation.bluetooth.rfcomm.subprocess.run",
        side_effect=FileNotFoundError(),
    ):
        fallback = client.scan_channels(TARGET)
    assert [channel.channel for channel in fallback] == [1, 10]


def test_scan_timeout_and_error_return_empty() -> None:
    client = RFCOMMClient()
    with patch(
        "dfs.modules.exploitation.bluetooth.rfcomm.subprocess.run",
        side_effect=subprocess.TimeoutExpired("sdptool", 1),
    ):
        assert client.scan_channels(TARGET) == []
    with patch(
        "dfs.modules.exploitation.bluetooth.rfcomm.subprocess.run",
        side_effect=RuntimeError("broken"),
    ):
        assert client.scan_channels(TARGET) == []


def test_connect_success_send_receive_and_disconnect() -> None:
    sock = MagicMock()
    sock.send.return_value = 3
    sock.recv.return_value = b"ok"
    client = RFCOMMClient()
    with (
        patch(
            "dfs.modules.exploitation.bluetooth.rfcomm.socket_module.AF_BLUETOOTH", 31, create=True
        ),
        patch(
            "dfs.modules.exploitation.bluetooth.rfcomm.socket_module.BTPROTO_RFCOMM", 3, create=True
        ),
        patch("dfs.modules.exploitation.bluetooth.rfcomm.socket_module.socket", return_value=sock),
    ):
        result = client.connect(TARGET, channel=7, timeout_s=2)

    assert result.success is True
    assert client.get_connection(TARGET, 7).state is RFCOMMState.CONNECTED
    sent = client.send(TARGET, b"abc", channel=7)
    received = client.receive(TARGET, channel=7)
    assert sent.success is True
    assert sent.metadata["bytes_sent"] == 3
    assert received.data == b"ok"
    assert client.get_connection(TARGET, 7).bytes_received == 2
    assert client.list_connections()

    disconnected = client.disconnect(TARGET, 7)
    assert disconnected.success is True
    sock.close.assert_called_once()
    assert client.get_connection(TARGET, 7) is None
    assert client.disconnect(TARGET, 7).error == "Not connected"


def test_connect_platform_unsupported_timeout_and_os_error() -> None:
    client = RFCOMMClient()
    with patch(
        "dfs.modules.exploitation.bluetooth.rfcomm.socket_module.AF_BLUETOOTH", None, create=True
    ):
        result = client.connect(TARGET)
    assert result.success is False
    assert "not supported" in result.error

    sock = MagicMock()
    sock.connect.side_effect = TimeoutError()
    with (
        patch(
            "dfs.modules.exploitation.bluetooth.rfcomm.socket_module.AF_BLUETOOTH", 31, create=True
        ),
        patch(
            "dfs.modules.exploitation.bluetooth.rfcomm.socket_module.BTPROTO_RFCOMM", 3, create=True
        ),
        patch("dfs.modules.exploitation.bluetooth.rfcomm.socket_module.socket", return_value=sock),
    ):
        result = client.connect(TARGET)
    assert result.error == "Connection timeout"

    sock.connect.side_effect = OSError("refused")
    with (
        patch(
            "dfs.modules.exploitation.bluetooth.rfcomm.socket_module.AF_BLUETOOTH", 31, create=True
        ),
        patch(
            "dfs.modules.exploitation.bluetooth.rfcomm.socket_module.BTPROTO_RFCOMM", 3, create=True
        ),
        patch("dfs.modules.exploitation.bluetooth.rfcomm.socket_module.socket", return_value=sock),
    ):
        result = client.connect(TARGET)
    assert result.error == "refused"


def test_dry_run_and_transfer_missing_or_failing_socket() -> None:
    client = RFCOMMClient()
    assert client.connect(TARGET, dry_run=True).metadata["dry_run"] is True
    assert client.send(TARGET, b"x").error == "Not connected"
    assert client.receive(TARGET).error == "Not connected"

    client._connections[f"{TARGET}:1"] = MagicMock(socket=None)
    assert client.send(TARGET, b"x").error == "No socket available"
    assert client.receive(TARGET).error == "No socket available"

    sock = MagicMock()
    sock.send.side_effect = TimeoutError()
    client._connections[f"{TARGET}:2"] = MagicMock(socket=sock)
    assert client.send(TARGET, b"x", channel=2).error == "Send timeout"
    sock.send.side_effect = OSError("send failed")
    assert client.send(TARGET, b"x", channel=2).error == "send failed"

    sock.recv.side_effect = TimeoutError()
    assert client.receive(TARGET, channel=2).error == "Receive timeout"
    sock.recv.side_effect = OSError("receive failed")
    assert client.receive(TARGET, channel=2).error == "receive failed"


def test_disconnect_failure_and_result_helpers() -> None:
    client = RFCOMMClient()
    sock = MagicMock()
    sock.close.side_effect = OSError("close failed")
    client._connections[f"{TARGET}:1"] = MagicMock(socket=sock)
    result = client.disconnect(TARGET)
    assert result.success is False
    assert result.error == "close failed"

    assert client.get_service_channel("Serial Port Profile") == 1
    assert client.get_service_channel("unknown") is None
    assert client._require_rfcomm_constants() if hasattr(socket, "AF_BLUETOOTH") else True
