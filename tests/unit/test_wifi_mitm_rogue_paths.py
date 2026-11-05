"""Deterministic coverage for Wi-Fi MITM and rogue AP paths."""

import io
import ipaddress
from unittest.mock import MagicMock, patch

import pytest

from dfs.modules.exploitation.wifi import rogue_ap as rogue_ap_module
from dfs.modules.exploitation.wifi.mitm import MITMAttack, MITMConfig, MITMMethod, MITMState
from dfs.modules.exploitation.wifi.rogue_ap import RogueAP, RogueAPConfig, RogueAPState

CONFIG = MITMConfig(MITMMethod.ARP_SPOOF, "192.0.2.10", "192.0.2.1")


def _running_process() -> MagicMock:
    process = MagicMock()
    process.poll.return_value = None
    return process


def test_mitm_arp_start_and_timed_run() -> None:
    process = _running_process()
    with (
        patch("dfs.modules.exploitation.wifi.mitm.subprocess.Popen", return_value=process),
        patch("dfs.modules.exploitation.wifi.mitm.subprocess.run"),
        patch("dfs.modules.exploitation.wifi.mitm.time.sleep"),
    ):
        attack = MITMAttack()
        result = attack.start(CONFIG, duration_s=1)

    assert result.success is True
    assert result.state is MITMState.RUNNING
    process.terminate.assert_called_once()


def test_mitm_falls_back_to_ettercap() -> None:
    process = _running_process()
    with (
        patch(
            "dfs.modules.exploitation.wifi.mitm.subprocess.Popen",
            side_effect=[FileNotFoundError(), process],
        ) as popen,
        patch("dfs.modules.exploitation.wifi.mitm.time.sleep"),
    ):
        result = MITMAttack("ettercap")._start_arp_spoof(CONFIG)

    assert result.success is True
    assert popen.call_count == 2
    assert popen.call_args_list[1].args[0][0] == "ettercap"


def test_mitm_reports_exited_and_unknown_methods() -> None:
    exited = MagicMock()
    exited.poll.return_value = 1
    with (
        patch("dfs.modules.exploitation.wifi.mitm.subprocess.Popen", return_value=exited),
        patch("dfs.modules.exploitation.wifi.mitm.time.sleep"),
    ):
        result = MITMAttack()._start_arp_spoof(CONFIG)
    assert result.success is False
    assert result.error == "arpspoof exited immediately"

    unsupported = MITMConfig(MITMMethod.SSL_STRIP, CONFIG.target, CONFIG.gateway)
    result = MITMAttack().start(unsupported)
    assert result.state is MITMState.FAILED
    assert "not implemented" in result.error


def test_mitm_dns_spoof_and_failure_paths() -> None:
    process = _running_process()
    with (
        patch("dfs.modules.exploitation.wifi.mitm.subprocess.Popen", return_value=process),
        patch("dfs.modules.exploitation.wifi.mitm.time.sleep"),
    ):
        config = MITMConfig(
            MITMMethod.DNS_SPOOF,
            CONFIG.target,
            CONFIG.gateway,
            dns_mappings={"example.test": "192.0.2.99"},
        )
        result = MITMAttack()._start_dns_spoof(config)
    assert result.success is True

    with patch(
        "dfs.modules.exploitation.wifi.mitm.subprocess.Popen", side_effect=OSError("missing")
    ):
        result = MITMAttack()._start_arp_spoof(CONFIG)
    assert result.success is False
    assert "missing" in result.error


def test_mitm_dry_run_and_stop_cleanup_fallback() -> None:
    attack = MITMAttack()
    result = attack.start(CONFIG, dry_run=True)
    assert result.success is True
    assert result.to_dict()["config"]["method"] == "arp_spoof"

    process = _running_process()
    process.wait.side_effect = TimeoutError()
    attack._mitm_process = process
    with patch("dfs.modules.exploitation.wifi.mitm.subprocess.run"):
        assert attack.stop() is True
    process.kill.assert_called_once()


def test_rogue_ap_deploys_and_stops_processes() -> None:
    hostapd = _running_process()
    dnsmasq = _running_process()
    with (
        patch(
            "dfs.modules.exploitation.wifi.rogue_ap.subprocess.Popen",
            side_effect=[hostapd, dnsmasq],
        ),
        patch("dfs.modules.exploitation.wifi.rogue_ap.subprocess.run"),
        patch("dfs.modules.exploitation.wifi.rogue_ap.time.sleep"),
    ):
        result = RogueAP().deploy(RogueAPConfig("TestAP"), duration_s=1)

    assert result.success is True
    assert result.state is RogueAPState.RUNNING
    hostapd.terminate.assert_called_once()
    dnsmasq.terminate.assert_called_once()


def test_rogue_ap_start_and_dnsmasq_failures() -> None:
    exited = MagicMock()
    exited.poll.return_value = 1
    with (
        patch("dfs.modules.exploitation.wifi.rogue_ap.subprocess.Popen", return_value=exited),
        patch("dfs.modules.exploitation.wifi.rogue_ap.time.sleep"),
    ):
        result = RogueAP()._start_hostapd("/tmp/ap.conf")
    assert result.success is False
    assert result.error == "hostapd exited immediately"

    with patch(
        "dfs.modules.exploitation.wifi.rogue_ap.subprocess.Popen", side_effect=OSError("missing")
    ):
        assert RogueAP()._start_dnsmasq(RogueAPConfig("TestAP")) is False


def test_rogue_ap_hands_dnsmasq_a_valid_pool() -> None:
    """The range ended at ``192.0.2.1100`` — not an IPv4 address (F-11a).

    dnsmasq validates its range and exits on that value, so the AP handed out
    no lease at all while ``deploy`` reported it running.
    """
    process = _running_process()
    with patch(
        "dfs.modules.exploitation.wifi.rogue_ap.subprocess.Popen", return_value=process
    ) as popen:
        assert RogueAP()._start_dnsmasq(RogueAPConfig("TestAP")) is True

    argv = popen.call_args.args[0]
    range_argument = next(arg for arg in argv if arg.startswith("--dhcp-range="))
    start, end, lease = range_argument.split("=", 1)[1].split(",")
    assert ipaddress.IPv4Address(start) < ipaddress.IPv4Address(end)
    assert ipaddress.IPv4Address(end) in ipaddress.IPv4Network("192.0.2.0/24")
    assert lease == "12h"


def test_an_invalid_pool_fails_before_dnsmasq_is_started(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A future typo in the pool must fail here, not silently in dnsmasq (R1)."""
    monkeypatch.setattr(rogue_ap_module, "DHCP_POOL", ("192.0.2.110", "192.0.2.1100"))
    with patch("dfs.modules.exploitation.wifi.rogue_ap.subprocess.Popen") as popen:
        assert RogueAP()._start_dnsmasq(RogueAPConfig("TestAP")) is False
    popen.assert_not_called()


def test_a_dnsmasq_that_exits_fails_the_deployment() -> None:
    """``Popen`` succeeding is not a DHCP server up (F-11b, F-11c).

    The old code returned ``True`` the moment the process was spawned, then set
    ``state=RUNNING`` and ``success=True``, so a deployment with no DHCP looked
    like a working access point and a client that never associated looked like
    a property of the target.
    """
    hostapd = _running_process()
    dnsmasq = MagicMock()
    dnsmasq.poll.return_value = 1
    dnsmasq.stderr = io.BytesIO(b"dnsmasq: bad dhcp-range at line 0\n")
    with (
        patch(
            "dfs.modules.exploitation.wifi.rogue_ap.subprocess.Popen",
            side_effect=[hostapd, dnsmasq],
        ),
        patch("dfs.modules.exploitation.wifi.rogue_ap.subprocess.run"),
        patch("dfs.modules.exploitation.wifi.rogue_ap.time.sleep"),
    ):
        result = RogueAP().deploy(RogueAPConfig("TestAP"), duration_s=1)

    assert result.success is False
    assert result.state is RogueAPState.FAILED
    assert "dnsmasq" in result.error
    assert "bad dhcp-range" in result.error
    # An AP left listening without DHCP is the defect, not the cleanup.
    hostapd.terminate.assert_called_once()


def test_rogue_ap_config_generation_and_cleanup_fallback() -> None:
    ap = RogueAP()
    config_path = ap._generate_hostapd_config(
        RogueAPConfig("Secure", encryption="wpa2", password="password", enable_karma=True)
    )
    with open(config_path, encoding="utf-8") as config_file:
        content = config_file.read()
    assert "wpa_passphrase=password" in content
    assert "ignore_broadcast_ssid=0" in content

    process = _running_process()
    process.wait.side_effect = TimeoutError()
    ap._hostapd_process = process
    with patch("dfs.modules.exploitation.wifi.rogue_ap.subprocess.run"):
        assert ap.stop("wlan0") is True
    process.kill.assert_called_once()
