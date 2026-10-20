"""Deterministic coverage for Wi-Fi Direct P2P paths."""

from unittest.mock import MagicMock, patch

from dfs.modules.exploitation.wifi.p2p import P2PExploit, P2PState

TARGET = "00:11:22:33:44:55"


def test_discover_success_parses_peers_and_cleans_up() -> None:
    exploit = P2PExploit("wpa_cli")
    responses = [
        MagicMock(returncode=0),
        MagicMock(returncode=0),
        MagicMock(returncode=0, stdout=f"{TARGET}\ninvalid\nAA:BB:CC:DD:EE:FF\n"),
        MagicMock(returncode=0),
    ]
    with (
        patch("dfs.modules.exploitation.wifi.p2p.subprocess.run", side_effect=responses) as run,
        patch("dfs.modules.exploitation.wifi.p2p.time.sleep"),
    ):
        result = exploit.discover("wlan0", duration_s=0)

    assert result.success is True
    assert result.state is P2PState.DISCOVERED
    assert [device.mac_address for device in result.devices] == [TARGET, "AA:BB:CC:DD:EE:FF"]
    assert exploit._p2p_enabled is False
    assert run.call_count == 4


def test_discover_start_failure_returns_failed_and_disables() -> None:
    exploit = P2PExploit()
    with patch(
        "dfs.modules.exploitation.wifi.p2p.subprocess.run",
        side_effect=[MagicMock(returncode=0), MagicMock(returncode=1), MagicMock(returncode=0)],
    ):
        result = exploit.discover(duration_s=0)

    assert result.success is False
    assert result.state is P2PState.FAILED
    assert result.error == "Failed to start P2P discovery"


def test_discover_handles_enable_exception() -> None:
    exploit = P2PExploit()
    with patch(
        "dfs.modules.exploitation.wifi.p2p.subprocess.run",
        side_effect=OSError("wpa_cli unavailable"),
    ):
        result = exploit.discover(duration_s=0)

    assert result.success is False
    assert result.state is P2PState.FAILED
    assert result.error == "Failed to start P2P discovery"


def test_connect_success_uses_pin_and_cleans_up() -> None:
    exploit = P2PExploit()
    responses = [
        MagicMock(returncode=0),
        MagicMock(returncode=0),
        MagicMock(returncode=0),
        MagicMock(returncode=0),
    ]
    with (
        patch("dfs.modules.exploitation.wifi.p2p.subprocess.run", side_effect=responses) as run,
        patch("dfs.modules.exploitation.wifi.p2p.time.sleep"),
    ):
        result = exploit.connect(TARGET, interface="wlan1", pin="12345670")

    assert result.success is True
    assert result.state is P2PState.CONNECTED
    assert result.connected_device is not None
    assert result.connected_device.mac_address == TARGET
    assert run.call_args_list[1].args[0][-2:] == ["pin", "12345670"]


def test_connect_without_pin_uses_pbc() -> None:
    exploit = P2PExploit()
    with (
        patch(
            "dfs.modules.exploitation.wifi.p2p.subprocess.run",
            side_effect=[
                MagicMock(returncode=0),
                MagicMock(returncode=0),
                MagicMock(returncode=0),
                MagicMock(returncode=0),
            ],
        ),
        patch("dfs.modules.exploitation.wifi.p2p.time.sleep"),
    ):
        result = exploit.connect(TARGET, pin=None)

    assert result.success is True
    assert result.connected_device is not None


def test_connect_failure_and_helper_exceptions() -> None:
    exploit = P2PExploit()
    with patch(
        "dfs.modules.exploitation.wifi.p2p.subprocess.run",
        side_effect=[MagicMock(returncode=0), MagicMock(returncode=1), MagicMock(returncode=0)],
    ):
        result = exploit.connect(TARGET)
    assert result.success is False
    assert result.state is P2PState.FAILED
    assert result.error == "Failed to initiate connection"

    with patch(
        "dfs.modules.exploitation.wifi.p2p.subprocess.run",
        side_effect=OSError("missing"),
    ):
        assert exploit._get_peers("wlan0") == []
        assert exploit._initiate_connection(TARGET, "wlan0", None) is False
        assert exploit._check_connection(TARGET, "wlan0") is False
        assert exploit._disable_p2p("wlan0") is False


def test_models_serialize_and_dry_run_paths() -> None:
    exploit = P2PExploit()
    discovery = exploit.discover(dry_run=True)
    connection = exploit.connect(TARGET, dry_run=True)

    assert discovery.to_dict()["devices"][0]["role"] == "client"
    assert connection.to_dict()["connected_device"]["ip_address"] == "192.0.2.11"
