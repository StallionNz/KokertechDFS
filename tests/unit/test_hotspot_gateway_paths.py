"""Focused coverage for HotspotGateway network and exploit branches."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from dfs.modules.exploitation.hotspot.gateway import (
    GatewayInfo,
    GatewayState,
    HotspotGateway,
)


def test_enumerate_success_collects_gateway_details() -> None:
    """Enumeration records MAC, open services, device identity, and vulnerabilities."""
    gateway = HotspotGateway()
    with (
        patch.object(gateway, "_is_reachable", return_value=True),
        patch.object(gateway, "_get_mac_address", return_value="00:11:22:33:44:55"),
        patch.object(gateway, "_scan_ports", return_value=[80, 443, 8080]),
        patch.object(
            gateway, "_identify_device", return_value={"model": "Android", "android_version": "11"}
        ),
    ):
        result = gateway.enumerate("192.0.2.20")

    assert result.success is True
    assert result.state == GatewayState.COMPLETED
    assert result.gateway is not None
    assert result.gateway.mac_address == "00:11:22:33:44:55"
    assert result.gateway.metadata == {
        "open_ports": [80, 443, 8080],
        "http_available": True,
        "https_available": True,
        "admin_panel": True,
    }
    assert result.gateway.vulnerabilities == ["CVE-2021-0394"]


def test_enumerate_unreachable_and_internal_error() -> None:
    """Enumeration reports both reachability and unexpected failures."""
    gateway = HotspotGateway()
    with patch.object(gateway, "_is_reachable", return_value=False):
        unreachable = gateway.enumerate("192.0.2.20")
    assert unreachable.state == GatewayState.FAILED
    assert unreachable.error == "Gateway 192.0.2.20 is not reachable"

    with patch.object(gateway, "_is_reachable", side_effect=RuntimeError("scanner failed")):
        failed = gateway.enumerate("192.0.2.20")
    assert failed.state == GatewayState.FAILED
    assert failed.error == "scanner failed"


def test_exploit_dispatch_and_failures() -> None:
    """Exploit dispatch handles config success, DNS placeholder, unknown types, and enum failure."""
    gateway = HotspotGateway()
    enum = MagicMock(success=True, gateway=GatewayInfo("192.0.2.20"))
    with (
        patch.object(gateway, "enumerate", return_value=enum),
        patch.object(
            gateway,
            "_exploit_config_dump",
            return_value=MagicMock(success=True, error=None),
        ),
    ):
        config = gateway.exploit("192.0.2.20", "config_dump")
    assert config.success is True
    assert config.state == GatewayState.COMPLETED

    with patch.object(gateway, "enumerate", return_value=enum):
        dns = gateway.exploit("192.0.2.20", "dns_hijack")
        unknown = gateway.exploit("192.0.2.20", "unknown")
    assert dns.error == "DNS hijacking not implemented"
    assert dns.state == GatewayState.NOT_STARTED
    assert unknown.error == "Unknown exploit type: unknown"
    assert unknown.state == GatewayState.FAILED

    with patch.object(gateway, "enumerate", return_value=MagicMock(success=False)):
        failed = gateway.exploit("192.0.2.20")
    assert failed.error == "Enumeration failed"
    assert failed.state == GatewayState.FAILED


def test_network_helpers_and_vulnerability_rules() -> None:
    """Network helpers handle failures and vulnerability rules remain deterministic."""
    gateway = HotspotGateway()
    with patch(
        "dfs.modules.exploitation.hotspot.gateway.subprocess.run", side_effect=OSError("no ping")
    ):
        assert gateway._is_reachable("192.0.2.20") is False
        assert gateway._get_mac_address("192.0.2.20") is None
        assert gateway._identify_device("192.0.2.20")["model"] == "Unknown"

    with patch("dfs.modules.exploitation.hotspot.gateway.socket.socket") as socket_factory:
        socket_factory.return_value.connect_ex.side_effect = [0, 1, OSError("closed")]
        assert gateway._scan_ports("192.0.2.20", [80, 443, 8080]) == [80]

    assert gateway._check_vulnerabilities(GatewayInfo("x", android_version="10")) == [
        "CVE-2020-0022"
    ]
    assert gateway._check_vulnerabilities(GatewayInfo("x", android_version="13")) == []


def test_config_dump_success_failure_and_exception() -> None:
    """Config dump reports response, command failure, and subprocess exceptions."""
    gateway = HotspotGateway()
    with patch(
        "dfs.modules.exploitation.hotspot.gateway.subprocess.run",
        return_value=MagicMock(returncode=0, stdout="secret=config", stderr=""),
    ):
        success = gateway._exploit_config_dump("192.0.2.20")
    assert success.success is True
    assert success.metadata["config_dump"] == "secret=config"

    with patch(
        "dfs.modules.exploitation.hotspot.gateway.subprocess.run",
        return_value=MagicMock(returncode=1, stdout="", stderr="failed"),
    ):
        failed = gateway._exploit_config_dump("192.0.2.20")
    assert failed.success is False
    assert failed.error == "Config endpoint not accessible"

    with patch(
        "dfs.modules.exploitation.hotspot.gateway.subprocess.run",
        side_effect=OSError("curl missing"),
    ):
        error = gateway._exploit_config_dump("192.0.2.20")
    assert error.error == "curl missing"
