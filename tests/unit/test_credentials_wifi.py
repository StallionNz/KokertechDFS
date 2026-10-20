from dfs.modules.credentials.wifi import _parse_wpa_supplicant


def test_parse_wpa_supplicant_basic() -> None:
    text = """
network={
    ssid="HomeWiFi"
    psk="secret"
}
""".lstrip()
    creds = _parse_wpa_supplicant(text)
    assert creds[0].ssid == "HomeWiFi"
    assert creds[0].psk == "secret"


def test_parse_softap_conf() -> None:
    from dfs.modules.credentials._wifi_parse import parse_softap_conf

    text = """
    SSID="HotspotGuest"
    Passphrase="GuestPassword123"
    SecurityType=WPA2
    """.strip()
    creds = parse_softap_conf(text)
    assert len(creds) == 1
    assert creds[0][0] == "HotspotGuest"
    assert creds[0][1] == "GuestPassword123"
    assert creds[0][2] == "WPA2"


def test_format_wifi_qr_code() -> None:
    from dfs.modules.credentials.wifi import WifiCredential, format_wifi_qr_code

    c1 = WifiCredential(ssid="Office-Net", psk="Pass;word:123", security="WPA2-PSK")
    qr1 = format_wifi_qr_code(c1)
    assert qr1 == "WIFI:S:Office-Net;T:WPA;P:Pass\\;word\\:123;;"

    c2 = WifiCredential(ssid="OpenWiFi", psk=None, security=None)
    qr2 = format_wifi_qr_code(c2)
    assert qr2 == "WIFI:S:OpenWiFi;T:nopass;;"
