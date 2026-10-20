"""Focused coverage for Wi-Fi scanner and WPS attack paths."""

import subprocess
from unittest.mock import MagicMock, patch

from dfs.modules.exploitation.wifi.scanner import WifiNetwork, WifiScanner
from dfs.modules.exploitation.wifi.wps import WpsAttacker

WIFI_TARGET = "aa:bb:cc:dd:ee:ff"


def test_scanner_nmcli_fallback_and_target_conversion() -> None:
    scanner = WifiScanner()
    nmcli = MagicMock(
        returncode=0,
        stdout="aabbccddeeff:Open:6:72:\n112233445566:Corp:11:45:WPA2\n",
    )
    with patch(
        "dfs.modules.exploitation.wifi.scanner.subprocess.run",
        side_effect=[FileNotFoundError(), nmcli],
    ):
        result = scanner.scan(wps=False)

    assert len(result.targets) == 2
    assert result.targets[0].connection_vectors[0].auth_required is False
    assert result.targets[0].connection_vectors[0].exploit_potential.value == "critical"
    assert result.metadata["networks_found"] == 2


def test_scanner_iw_parser_and_wps_detection() -> None:
    scanner = WifiScanner()
    iw_output = MagicMock(
        returncode=0,
        stdout=(
            "Interface wlan0\n"
            "BSS aa:bb:cc:dd:ee:ff(on wlan0)\n"
            "SSID: TestNet\n"
            "channel: 6\n"
            "signal: -42.00 dBm\n"
            "capability: WEP\n"
        ),
    )
    with patch(
        "dfs.modules.exploitation.wifi.scanner.subprocess.run",
        side_effect=[
            iw_output,
            MagicMock(),
            MagicMock(),
            iw_output,
            MagicMock(stdout=f"{WIFI_TARGET} x\n"),
        ],
    ):
        result = scanner.scan()

    target = result.targets[0]
    assert target.device_info["ssid"] == "TestNet"
    assert target.device_info["channel"] == 6
    assert target.connection_vectors[0].known_vulnerabilities == [
        "WPS-PixieDust",
        "WPS-BruteForce",
        "WEP-Cracking",
    ]


def test_scanner_helpers_cover_invalid_values_and_fallback_wps() -> None:
    scanner = WifiScanner()
    assert scanner._parse_signal("bad signal") == -100
    assert scanner._parse_signal("") == -100

    networks = [WifiNetwork(WIFI_TARGET, security="WPS")]
    with patch(
        "dfs.modules.exploitation.wifi.scanner.subprocess.run",
        side_effect=FileNotFoundError(),
    ):
        checked = scanner._check_wps(networks)
    assert checked[0].wps is True

    with patch(
        "dfs.modules.exploitation.wifi.scanner.subprocess.run",
        side_effect=subprocess.TimeoutExpired("nmcli", 1),
    ):
        assert scanner._scan_nmcli() == []


def test_wps_attack_methods_and_result_conversion() -> None:
    attacker = WpsAttacker()
    assert attacker.attack(WIFI_TARGET, dry_run=True).success is True
    assert attacker.attack(WIFI_TARGET, method="invalid").error == "Unknown method: invalid"

    success = MagicMock(returncode=0, stdout="WPS PIN: 12345670\nWPA PSK: 'secret'\n")
    with patch("dfs.modules.exploitation.wifi.wps.subprocess.run", return_value=success):
        result = attacker.attack(WIFI_TARGET, method="pixie")
    assert result.success is True
    assert result.pin == "12345670"
    assert result.password == "secret"
    converted = attacker.to_exploit_result(result)
    assert converted.success is True
    assert converted.metadata["password"] == "secret"


def test_wps_failure_timeout_and_missing_binary_paths() -> None:
    attacker = WpsAttacker()
    with patch(
        "dfs.modules.exploitation.wifi.wps.subprocess.run",
        side_effect=FileNotFoundError(),
    ):
        assert "not installed" in attacker.attack(WIFI_TARGET, method="pixie").error
        assert "not installed" in attacker.attack(WIFI_TARGET, method="brute").error

    with patch(
        "dfs.modules.exploitation.wifi.wps.subprocess.run",
        side_effect=subprocess.TimeoutExpired("reaver", 1),
    ):
        assert "timed out" in attacker.attack(WIFI_TARGET, method="pixie").error
        assert "timed out" in attacker.attack(WIFI_TARGET, method="brute").error

    with patch(
        "dfs.modules.exploitation.wifi.wps.subprocess.run",
        return_value=MagicMock(returncode=0, stdout="WPS locked\n"),
    ):
        assert "Pixie Dust attack failed" in attacker.attack(WIFI_TARGET, method="pixie").error


def test_wps_extractors_and_null_pin() -> None:
    attacker = WpsAttacker()
    assert attacker._extract_pin("nothing") is None
    assert attacker._extract_password("nothing") is None

    with patch(
        "dfs.modules.exploitation.wifi.wps.subprocess.run",
        return_value=MagicMock(returncode=0, stdout="WPS PIN: 00000000\npassword: test\n"),
    ):
        result = attacker.attack(WIFI_TARGET, method="nullpin")
    assert result.success is True
    assert result.pin == ""
    assert result.password == "test"
