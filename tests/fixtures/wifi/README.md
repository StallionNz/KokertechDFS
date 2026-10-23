# Wi-Fi handshake fixtures

`eapol_4way.cap` is a real 802.11 capture, not a transcript: six packets behind a
radiotap header — one beacon, the four EAPOL-Key messages of a WPA2 4-way
handshake and one HTTP data frame. It is generated deterministically by
`build_eapol_4way.py` (scapy 2.7.0) and committed so the detection path has an
input that needs neither a device nor a monitor-mode adapter:

```bash
./.venv/Scripts/python.exe tests/fixtures/wifi/build_eapol_4way.py
```

`eapol_4way.tshark-msgnrs.txt` is that capture's stdout from the query the check
runs, recorded with TShark 4.4.19:

```bash
tshark -r eapol_4way.cap -Y "eapol.type == 3" -T fields -e wlan_rsna_eapol.keydes.msgnr
# 1
# 2
# 3
# 4
```

tshark's summary column for the same frames reads:

```
2  aa:bb:cc:dd:ee:ff → 11:22:33:44:55:66  EAPOL 139  Key (Message 1 of 4)
3  11:22:33:44:55:66 → aa:bb:cc:dd:ee:ff  EAPOL 139  Key (Message 2 of 4)
4  aa:bb:cc:dd:ee:ff → 11:22:33:44:55:66  EAPOL 139  Key (Message 3 of 4)
5  11:22:33:44:55:66 → aa:bb:cc:dd:ee:ff  EAPOL 139  Key (Message 4 of 4)
```

— never the word "handshake", which is why the previous check, a substring test
over that column, reported this capture as holding none. The summary text is
quoted here only as the evidence for that change; the test pins the field output
instead, because the summary is a presentation detail any Wireshark release may
reword.

Both files are committed: the `.cap` is exempted from the `*.cap` rule in
`.gitignore` (that rule keeps scan output out of the tree), and `.gitattributes`
marks it binary so Git never rewrites its bytes.

The rule was also checked against a capture from the wild, Wireshark's public
`wpa-Induction.pcap` (179 KB, from the SampleCaptures wiki; not committed, since
it is third-party material and no test may fetch it). Real TShark 4.4.19 reports
message numbers `1 2 3 4` for it, its summary never says "handshake", and
`_check_handshake` answers `FOUND` — the same defect and the same fix on a
capture nothing in this repository generated.
