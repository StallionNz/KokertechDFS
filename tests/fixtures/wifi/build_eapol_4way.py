"""Build a real 802.11 capture holding a WPA 4-way handshake.

Six packets: a beacon, the four EAPOL-Key messages and one HTTP data frame, so
the fixture exercises the same path airodump-ng writes. Run this to regenerate
``eapol_4way.cap`` beside it; the output is deterministic.
"""

from __future__ import annotations

import pathlib

from scapy.all import LLC, SNAP, Dot11, Dot11Beacon, RadioTap, Raw, wrpcap
from scapy.layers.eap import EAPOL, EAPOL_KEY

BSSID = "aa:bb:cc:dd:ee:ff"
STA = "11:22:33:44:55:66"
ANONCE = bytes(range(32))
SNONCE = bytes(range(32, 64))
MIC = b"\x11" * 16


def eapol_key(
    *, ack: bool, mic: bool, install: bool, secure: bool, replay: int, nonce: bytes, from_ap: bool
):
    key = EAPOL_KEY(
        key_descriptor_type=2,
        key_descriptor_type_version=2,
        # Pairwise key (4-way) rather than Group/SMK: the Key Type bit is what
        # makes tshark report this as a 4-way handshake and not two group
        # handshakes, so a capture without it tests nothing.
        key_type=1,
        key_length=16,
        key_replay_counter=replay,
        key_nonce=nonce,
        key_iv=b"\x00" * 16,
        key_rsc=b"\x00" * 8,
        key_id=b"\x00" * 8,
        key_mic=MIC if mic else b"\x00" * 16,
        key_data_length=0,
    )
    key.key_ack = 1 if ack else 0
    key.has_key_mic = 1 if mic else 0
    key.install = 1 if install else 0
    key.secure = 1 if secure else 0
    key.encrypted_key_data = 0

    dot11 = Dot11(
        type=2,
        subtype=0,
        addr1=STA if from_ap else BSSID,
        addr2=BSSID if from_ap else STA,
        addr3=BSSID,
        FCfield="from_DS" if from_ap else "to_DS",
    )
    return (
        RadioTap()
        / dot11
        / LLC(dsap=0xAA, ssap=0xAA, ctrl=3)
        / SNAP(OUI=0, code=0x888E)
        / EAPOL(version=2, type=3)
        / key
    )


def main() -> None:
    packets = [
        RadioTap()
        / Dot11(type=0, subtype=8, addr1="ff:ff:ff:ff:ff:ff", addr2=BSSID, addr3=BSSID)
        / Dot11Beacon(cap="ESS+privacy")
        / Raw(b"\x00\x00" + b"CorpWiFi" + b"\x01\x08\x82\x84\x8b\x96\x0c\x12\x18\x24"),
        eapol_key(
            ack=True, mic=False, install=False, secure=False, replay=1, nonce=ANONCE, from_ap=True
        ),
        eapol_key(
            ack=False, mic=True, install=False, secure=False, replay=1, nonce=SNONCE, from_ap=False
        ),
        eapol_key(
            ack=True, mic=True, install=True, secure=True, replay=2, nonce=ANONCE, from_ap=True
        ),
        eapol_key(
            ack=False,
            mic=True,
            install=False,
            secure=True,
            replay=2,
            nonce=b"\x00" * 32,
            from_ap=False,
        ),
        RadioTap()
        / Dot11(type=2, subtype=0, addr1=STA, addr2=BSSID, addr3=BSSID, FCfield="from_DS")
        / LLC()
        / SNAP(code=0x0800)
        / Raw(b"GET / HTTP/1.1\r\nHost: example\r\n\r\n"),
    ]
    out = pathlib.Path(__file__).with_name("eapol_4way.cap")
    wrpcap(str(out), packets)
    print(f"wrote {out} ({out.stat().st_size} bytes, {len(packets)} packets)")


if __name__ == "__main__":
    main()
