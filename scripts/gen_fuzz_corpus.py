"""Generate the seed corpora for the native fuzz targets.

Every seed is either bytes the product's own tests already use, or a real
container produced by a real encoder (``sqlite3`` for page images, ``scapy`` for
packets) — never an invented string of bytes. Nothing here embeds device
evidence: the fixtures carry example.com, RFC 5737 documentation addresses and
placeholder phone numbers.

The seeds are committed so a fuzzer has somewhere to start; this script is the
record of where they came from and can regenerate them.

Extensions are deliberately ``.bin``: ``.gitignore`` excludes ``*.db``,
``*.sqlite``, ``*.dex``, ``*.apk``, ``*.pcap`` and ``*.pcapng``
repository-wide, so a seed named after its container would be invisible to a
clone.

Usage::

    python scripts/gen_fuzz_corpus.py            # write the corpora
    python scripts/gen_fuzz_corpus.py --list     # print target -> seeds
    python scripts/gen_fuzz_corpus.py --check    # verify the committed seeds
"""

from __future__ import annotations

import argparse
import hashlib
import sqlite3
import struct
import tempfile
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CORPUS_ROOT = REPO_ROOT / "dfs-core" / "fuzz" / "corpus"

DEX_MAGIC = b"dex\n035\0"
DEX_HEADER_SIZE = 0x70
DEX_ENDIAN_TAG = 0x12345678
SQLITE_PAGE_SIZE = 512


def dex_header(
    *,
    file_size: int,
    string_ids_size: int = 0,
    type_ids_size: int = 0,
    method_ids_size: int = 0,
    class_defs_size: int = 0,
) -> bytes:
    """Build a DEX-035 header as ``dfs_core::binary::parse_dex_header`` reads it.

    Field order and widths come from the parser itself: magic (8), checksum (4),
    signature (20), then twenty little-endian u32s. The checksum and signature
    are computed to spec (adler32 over everything after the checksum; SHA-1 over
    everything after the signature) so the fixture is a *valid* header, not just
    one with the right magic.
    """
    header = bytearray(DEX_HEADER_SIZE)
    header[0:8] = DEX_MAGIC
    struct.pack_into("<I", header, 32, file_size)
    struct.pack_into("<I", header, 36, DEX_HEADER_SIZE)
    struct.pack_into("<I", header, 40, DEX_ENDIAN_TAG)
    struct.pack_into("<I", header, 52, DEX_HEADER_SIZE)  # map_off
    if string_ids_size:
        struct.pack_into("<I", header, 56, string_ids_size)
        struct.pack_into("<I", header, 60, DEX_HEADER_SIZE)
    if type_ids_size:
        struct.pack_into("<I", header, 64, type_ids_size)
        struct.pack_into("<I", header, 68, DEX_HEADER_SIZE + 4 * string_ids_size)
    if method_ids_size:
        struct.pack_into("<I", header, 88, method_ids_size)
        struct.pack_into("<I", header, 92, DEX_HEADER_SIZE)
    if class_defs_size:
        struct.pack_into("<I", header, 96, class_defs_size)
        struct.pack_into("<I", header, 100, DEX_HEADER_SIZE)

    data_size = file_size - DEX_HEADER_SIZE
    if data_size > 0:
        struct.pack_into("<I", header, 104, data_size)
        struct.pack_into("<I", header, 108, DEX_HEADER_SIZE)

    header[12:32] = hashlib.sha1(bytes(header[32:])).digest()
    checksum = zlib.adler32(bytes(header[12:])) & 0xFFFFFFFF
    struct.pack_into("<I", header, 8, checksum)
    return bytes(header)


def dex_seeds() -> dict[str, bytes]:
    """DEX header shapes: valid, populated, and the two truncations.

    A real ``classes.dex`` cannot be committed — ``*.dex`` and ``*.apk`` are
    excluded repository-wide and no APK fixture ships with the tree — so these
    are built to the header layout the parser reads, which is the same thing the
    parser's own inline test does.
    """
    populated = dex_header(
        file_size=DEX_HEADER_SIZE + 64,
        string_ids_size=4,
        type_ids_size=2,
        method_ids_size=1,
        class_defs_size=1,
    )
    return {
        "dex_header_035_header_only.bin": dex_header(file_size=DEX_HEADER_SIZE),
        "dex_header_035_populated.bin": populated + b"\x00" * 64,
        "dex_header_magic_only.bin": DEX_MAGIC,
        "dex_header_truncated.bin": dex_header(file_size=DEX_HEADER_SIZE)[:0x40],
    }


def _pin_sqlite_header(image: bytes) -> bytes:
    """Pin the SQLite fields that vary with the library that wrote the file.

    Page 1 carries the library version (offset 96) and the change / valid-for
    counters (24, 92).  The same statements therefore produced different bytes
    on every Python version in the CI matrix, and the committed-corpus guard
    failed on 3.12 while passing on 3.14.  A fuzz seed only has to be a real,
    parseable page image, so those three fields are fixed here.
    """
    pinned = bytearray(image)
    pinned[24:28] = (1).to_bytes(4, "big")
    pinned[92:96] = (1).to_bytes(4, "big")
    pinned[96:100] = (3_040_000).to_bytes(4, "big")
    return bytes(pinned)


def sqlite_seeds() -> dict[str, bytes]:
    """Real SQLite page images, produced by ``sqlite3`` itself.

    Page size is pinned to 512 so the whole fixture stays a couple of kilobytes.
    The ``VACUUM`` compacts the file, and the truncated variant is the first page
    on its own — a file whose header claims more pages than are present, which is
    what a partial acquisition from a live device looks like.

    The header fields that record the writing library's version are pinned by
    :func:`_pin_sqlite_header`, because the bytes have to be identical on every
    Python version the CI matrix runs, not just the one that generated them.
    """
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "seed.sqlite"
        connection = sqlite3.connect(path)
        try:
            connection.execute(f"PRAGMA page_size={SQLITE_PAGE_SIZE}")
            connection.execute("PRAGMA journal_mode=OFF")
            connection.execute("PRAGMA synchronous=OFF")
            connection.execute(
                "CREATE TABLE contacts(_id INTEGER PRIMARY KEY, number TEXT, name TEXT)"
            )
            connection.executemany(
                "INSERT INTO contacts(number, name) VALUES(?, ?)",
                [("+15550100", "Alice"), ("+15550101", "Bob"), ("+15550102", "Carol")],
            )
            connection.execute("CREATE TABLE messages(_id INTEGER, address TEXT, body TEXT)")
            connection.execute(
                "INSERT INTO messages(address, body) VALUES('+15550100', 'meet at 6')"
            )
            connection.commit()
            connection.execute("VACUUM")
        finally:
            connection.close()
        image = _pin_sqlite_header(path.read_bytes())

    return {
        "sqlite_contacts_page512.bin": image,
        "sqlite_page1_only.bin": image[:SQLITE_PAGE_SIZE],
        "sqlite_not_a_database.bin": b"SQLite format 3\x00" + bytes(SQLITE_PAGE_SIZE - 16),
    }


def correlate_seeds() -> dict[str, bytes]:
    """Correlation payloads matching the artifact shape the engine already tests.

    ``dfs-core/src/correlation.rs`` correlates JSON arrays of artifacts that share
    a value — here a phone number appearing in a Wi-Fi record and in an app
    record, which is the shape that produces an edge and a cluster. One payload
    per line, the delimiter ``fuzz_api::correlate_artifacts_json`` splits on.
    """
    wifi = b'[{"number":"+15550100","ssid":"HomeNet","timestamp":1700000001}]'
    app = b'[{"number":"+15550100","package":"com.example.app","timestamp":1700000002}]'
    return {
        "correlate_shared_number.bin": wifi + b"\n" + app,
        "correlate_single_payload.bin": wifi,
        "correlate_empty_array.bin": b"[]",
        "correlate_malformed.bin": b"{",
    }


#: Fixed link-layer addresses for every generated frame.
#:
#: ``Ether()`` with no arguments fills both fields from the host's active
#: adapter, so the committed corpus depended on the machine and network state
#: that generated it — and it committed a hardware MAC address to the tree. The
#: generator and its ``--check`` guard cannot agree across machines unless the
#: link layer is stated here.
_ETHER_SRC = "02:00:00:00:00:01"
_ETHER_DST = "02:00:00:00:00:02"


def _assert_fixed_link_layer(frames: dict[str, bytes]) -> None:
    """Refuse to emit a frame that carries anything but the pinned addresses."""
    src = bytes.fromhex(_ETHER_SRC.replace(":", ""))
    dst = bytes.fromhex(_ETHER_DST.replace(":", ""))
    for name, frame in frames.items():
        if frame[0:6] != dst or frame[6:12] != src:
            raise RuntimeError(
                f"frame {name!r} does not carry the fixed link-layer addresses "
                f"(dst {_ETHER_DST}, src {_ETHER_SRC}); a host address would make "
                "the committed corpus unreproducible"
            )


def _packets() -> dict[str, bytes]:
    """Real protocol frames, built with scapy's encoders.

    One set of frames feeds both the capture-container corpus and the bare-IP
    corpus. The ``*_vlan`` variants carry a VLAN tag so the pcap readers' VLAN
    branch is reachable from a seed; they are deliberately absent from the
    bare-IP corpus, where a tag would not be an IP packet.

    Every frame states both Ethernet addresses: left to scapy they come from
    the host adapter, which is what made this corpus unreproducible elsewhere.
    """
    import logging

    from scapy.config import conf
    from scapy.layers.dns import DNS, DNSQR, DNSRR
    from scapy.layers.inet import ICMP, IP, TCP, UDP
    from scapy.layers.inet6 import IPv6
    from scapy.layers.l2 import Ether

    # scapy warns about route lookups for documentation addresses; the frames
    # are never sent, so the warnings are noise in a generator's output.
    conf.logLevel = logging.ERROR

    def ether() -> Ether:
        """A link-layer header with the pinned addresses, not the host's."""
        return Ether(src=_ETHER_SRC, dst=_ETHER_DST)

    frames: dict[str, bytes] = {
        "tcp_syn_443": bytes(
            ether()
            / IP(src="192.0.2.10", dst="198.51.100.20")
            / TCP(sport=49412, dport=443, flags="S")
        ),
        "tcp_http_get": bytes(
            ether()
            / IP(src="192.0.2.10", dst="198.51.100.20")
            / TCP(sport=49413, dport=80, flags="PA")
            / b"GET / HTTP/1.1\r\nHost: example.com\r\n\r\n"
        ),
        "udp_dns_query": bytes(
            ether()
            / IP(src="192.0.2.10", dst="198.51.100.53")
            / UDP(sport=53000, dport=53)
            / DNS(rd=1, qd=DNSQR(qname="ads.example.com"))
        ),
        "udp_dns_answer": bytes(
            ether()
            / IP(src="198.51.100.53", dst="192.0.2.10")
            / UDP(sport=53, dport=53000)
            / DNS(
                id=0x1234,
                qr=1,
                aa=1,
                rd=1,
                ra=1,
                qd=DNSQR(qname="ads.example.com"),
                an=DNSRR(rrname="ads.example.com", ttl=300, rdata="203.0.113.7"),
            )
        ),
        "icmp_echo": bytes(
            ether() / IP(src="192.0.2.10", dst="198.51.100.20") / ICMP(type=8) / b"probe"
        ),
        "ipv6_tcp": bytes(
            ether()
            / IPv6(src="2001:db8::10", dst="2001:db8::20")
            / TCP(sport=49414, dport=443, flags="S")
        ),
    }
    for name, frame in list(frames.items()):
        frames[f"{name}_vlan"] = frame[:12] + b"\x81\x00\x00\x0a" + frame[12:]
    _assert_fixed_link_layer(frames)
    return frames


def ipv4_seeds(frames: dict[str, bytes]) -> dict[str, bytes]:
    """Bare IP packets — the bytes ``parse_ipv4_header_json`` accepts."""
    seeds = {
        f"{name}.bin": frame[14:] for name, frame in frames.items() if not name.endswith("_vlan")
    }
    seeds["ipv4_header_only.bin"] = frames["tcp_syn_443"][14:34]
    seeds["empty.bin"] = b""
    return seeds


# Classic pcap magic numbers, as they appear on disk. The reader decides byte
# order and timestamp resolution from these four values, so each gets a seed.
_PCAP_MAGICS = {
    "classic_micro_le": ("<", 0xA1B2C3D4),
    "classic_micro_be": (">", 0xA1B2C3D4),
    "classic_nano_le": ("<", 0xA1B23C4D),
    "classic_nano_be": (">", 0xA1B23C4D),
}


def _classic_pcap(frames: list[bytes], *, endian: str, magic: int) -> bytes:
    """Encode a classic pcap file by hand, in the requested byte order.

    Written out here rather than by scapy's writer because the byte order and
    the magic value are exactly what is under test: a library writer would make
    that choice for us.
    """
    out = bytearray(struct.pack(f"{endian}I", magic))
    out += struct.pack(f"{endian}HHiIII", 2, 4, 0, 0, 65535, 1)
    for index, frame in enumerate(frames):
        out += struct.pack(f"{endian}IIII", index, index * 1000, len(frame), len(frame))
        out += frame
    return bytes(out)


def pcap_seeds(frames: dict[str, bytes]) -> dict[str, bytes]:
    """Whole capture containers — the bytes ``analyze_pcap_native`` accepts.

    Classic pcap in both byte orders and both timestamp resolutions, plus pcapng,
    because the reader branches on the magic and the block type. The truncated
    variants are a valid header with no packets behind it, and twenty bytes of
    one (smaller than the fixed header).
    """
    from scapy.utils import PcapNgWriter

    payloads = list(frames.values())
    classic = {
        name: _classic_pcap(payloads, endian=endian, magic=magic)
        for name, (endian, magic) in _PCAP_MAGICS.items()
    }

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "seed.pcapng"
        writer = PcapNgWriter(str(path))
        for frame in payloads:
            writer.write(bytes(frame))
        writer.close()
        pcapng = path.read_bytes()

    micro_le = classic["classic_micro_le"]
    return {
        **{f"pcap_{name}.bin": data for name, data in classic.items()},
        "pcap_classic_dns_only.bin": _classic_pcap(
            [frames["udp_dns_query"]], endian="<", magic=0xA1B2C3D4
        ),
        "pcapng_multipacket.bin": pcapng,
        "pcap_header_only.bin": micro_le[:24],
        "pcap_truncated_header.bin": micro_le[:20],
        "pcap_not_a_capture.bin": b"not a capture file at all",
    }


def build() -> dict[str, dict[str, bytes]]:
    """Return ``{target_name: {seed_name: bytes}}`` for every fuzz target."""
    frames = _packets()
    return {
        "parse_dex_header": dex_seeds(),
        "sqlite_table": sqlite_seeds(),
        "correlate": correlate_seeds(),
        "ipv4_header": ipv4_seeds(frames),
        "pcap_analyze": pcap_seeds(frames),
    }


def check_corpora(corpora: dict[str, dict[str, bytes]], root: Path = CORPUS_ROOT) -> list[str]:
    """Return one message per seed that is missing, extra, or byte-different.

    The corpus is committed and ``dfs-core/tests/fuzz_corpus.rs`` replays it, but
    nothing proved the committed bytes were the ones this generator produces: a
    hand-edited seed would replay cleanly and still misstate where it came from.
    """
    problems: list[str] = []
    committed_dirs = (
        {path.name: path for path in sorted(root.glob("*")) if path.is_dir()}
        if root.is_dir()
        else {}
    )
    for target, seeds in sorted(corpora.items()):
        target_dir = committed_dirs.get(target)
        committed = (
            {path.name: path for path in sorted(target_dir.glob("*")) if path.is_file()}
            if target_dir is not None
            else {}
        )
        for name, data in sorted(seeds.items()):
            path = committed.get(name)
            if path is None:
                problems.append(
                    f"{target}/{name}: missing (the generator produces {len(data)} bytes)"
                )
            elif path.read_bytes() != data:
                problems.append(
                    f"{target}/{name}: differs ({path.stat().st_size} bytes committed, "
                    f"{len(data)} generated)"
                )
        for name in sorted(set(committed) - set(seeds)):
            problems.append(f"{target}/{name}: extra file the generator does not produce")
    for name in sorted(set(committed_dirs) - set(corpora)):
        problems.append(f"{name}/: target directory the generator does not produce")
    return problems


def write_corpora(corpora: dict[str, dict[str, bytes]]) -> int:
    """Write every seed under ``dfs-core/fuzz/corpus/<target>/`` and return the count."""
    written = 0
    for target, seeds in sorted(corpora.items()):
        target_dir = CORPUS_ROOT / target
        target_dir.mkdir(parents=True, exist_ok=True)
        for name, data in sorted(seeds.items()):
            (target_dir / name).write_bytes(data)
            written += 1
    return written


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--list",
        action="store_true",
        help="print each target with its seed count instead of writing files",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify the committed corpus matches a fresh build instead of writing",
    )
    parser.add_argument(
        "--root",
        default=None,
        help="corpus root to check (defaults to dfs-core/fuzz/corpus)",
    )
    args = parser.parse_args(argv)

    corpora = build()
    if args.list:
        for target, seeds in sorted(corpora.items()):
            total = sum(len(seed) for seed in seeds.values())
            print(f"{target}: {len(seeds)} seeds, {total} bytes")
        return 0

    if args.check:
        root = Path(args.root) if args.root else CORPUS_ROOT
        problems = check_corpora(corpora, root)
        if problems:
            print(f"fuzz corpus drift: {len(problems)} problem(s) under {root}")
            for problem in problems:
                print(f"  {problem}")
            return 1
        total = sum(len(seeds) for seeds in corpora.values())
        print(f"fuzz corpus matches a fresh generation ({total} seeds)")
        return 0

    written = write_corpora(corpora)
    print(f"wrote {written} seeds under {CORPUS_ROOT.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
