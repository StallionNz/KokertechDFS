import pathlib
import struct

import pytest

from dfs.modules.extraction.media import _parse_exif_gps


def _gps_jpeg(pixels: int) -> bytes:
    """A minimal JPEG carrying GPS rationals, followed by ``pixels`` of scan data."""
    exif = bytearray(b"II*\x00")
    exif.extend(struct.pack("<I", 8))
    exif.extend(struct.pack("<H", 1))
    exif.extend(struct.pack("<HHI", 0x8825, 4, 1))
    exif.extend(struct.pack("<I", 26))
    exif.extend(struct.pack("<I", 0))
    while len(exif) < 26:
        exif.append(0)

    exif.extend(struct.pack("<H", 4))

    def entry(tag: int, typ: int, cnt: int, val: int) -> bytes:
        return struct.pack("<HHII", tag, typ, cnt, val)

    exif.extend(entry(1, 2, 2, int.from_bytes(b"N\x00\x00\x00", "little")))
    exif.extend(entry(2, 5, 3, 100))
    exif.extend(entry(3, 2, 2, int.from_bytes(b"E\x00\x00\x00", "little")))
    exif.extend(entry(4, 5, 3, 124))
    exif.extend(struct.pack("<I", 0))

    while len(exif) < 100:
        exif.append(0)
    for num in (1, 2, 3):
        exif.extend(struct.pack("<II", num, 1))
    while len(exif) < 124:
        exif.append(0)
    for num in (4, 5, 6):
        exif.extend(struct.pack("<II", num, 1))

    payload = b"Exif\x00\x00" + bytes(exif)
    seg_len = len(payload) + 2
    header = b"\xff\xd8" + b"\xff\xe1" + seg_len.to_bytes(2, "big") + payload
    return header + b"\xff\xda" + b"\x00" * pixels


class _Devices:
    def __init__(self, payload: bytes) -> None:
        self._payload = payload

    def has_root(self, serial: str) -> bool:
        return True

    def shell(self, serial: str, command: str, timeout_s: float = 0.0) -> str:
        if "ls -1pt" in command:
            return "big.jpg\n"
        if "stat -c %s" in command:
            return f"{len(self._payload)}\n"
        return ""

    def pull(
        self, serial: str, remote_path: str, local_path: pathlib.Path, timeout_s: float = 0.0
    ) -> None:
        local_path.write_bytes(self._payload)


def test_parse_exif_gps_empty() -> None:
    assert _parse_exif_gps(b"") == (None, None)


def test_extract_media_reads_only_a_header_of_a_large_jpeg(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from dfs.modules.extraction.media import extract_media_with_exif

    payload = _gps_jpeg(2 * 1024 * 1024)
    devices = _Devices(payload)

    def _refuse_whole_file_read(self: pathlib.Path) -> bytes:
        raise AssertionError("extraction read the whole JPEG instead of its header")

    monkeypatch.setattr(pathlib.Path, "read_bytes", _refuse_whole_file_read)

    rows = extract_media_with_exif(devices, "SER", limit=1)  # type: ignore[arg-type]

    assert rows[0].gps_lat == pytest.approx(1 + 2 / 60 + 3 / 3600)
    assert rows[0].gps_lon == pytest.approx(4 + 5 / 60 + 6 / 3600)


def test_exif_header_read_stops_at_the_cap(tmp_path: pathlib.Path) -> None:
    from dfs.modules.extraction.media import _EXIF_HEADER_BYTES, _read_exif_header

    big = tmp_path / "big.jpg"
    big.write_bytes(b"\xff\xd8" + b"\x00" * (_EXIF_HEADER_BYTES * 4))

    assert len(_read_exif_header(big)) == _EXIF_HEADER_BYTES

    small = tmp_path / "small.jpg"
    small.write_bytes(b"\xff\xd8" + b"\x00" * 10)
    assert _read_exif_header(small) == small.read_bytes()
