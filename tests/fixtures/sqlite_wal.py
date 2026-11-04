"""Build WAL files byte-for-byte the way SQLite writes them.

``dfs.modules.forensics.recovery`` reads a ``-wal`` beside a database, and the
fixtures it was tested with were 32 zero bytes followed by frame-shaped noise —
not a WAL at all. A reader that accepted them therefore accepted anything named
``-wal``, which is the defect these builders exist to test against.

The layout is the one in <https://www.sqlite.org/fileformat2.html#walformat>: a
32-byte header (magic, format version, page size, checkpoint sequence, salt and a
checksum pair) followed by frames, each a 24-byte header and one page. Both
checksums are the running pair SQLite keeps: each round adds one word into
``s1`` beside ``s2`` and the next into ``s2`` beside the new ``s1``. The magic's
low bit selects the word order (0x…82 native/little endian here, 0x…83 big
endian).
"""

from __future__ import annotations

WAL_MAGIC = 0x377F0682
WAL_MAGIC_BIG_ENDIAN = 0x377F0683
WAL_VERSION = 3007000
WAL_SALT = bytes.fromhex("1122334455667788")
WAL_HEADER_BYTES = 32
WAL_FRAME_HEADER_BYTES = 24

#: Where :func:`build` writes *page_text* inside the first frame's page, far
#: enough from the page header that a text run does not run into it.
PAGE_TEXT_OFFSET = 300


def checksum(data: bytes, s1: int, s2: int, *, big_endian_words: bool) -> tuple[int, int]:
    """The running WAL checksum pair over *data*, continued from ``(s1, s2)``.

    Two words per round, the first into ``s1`` and the second into ``s2`` —
    SQLite's ``walChecksumBytes`` — because a per-word transcription produces a
    checksum no real WAL carries.
    """
    order = "big" if big_endian_words else "little"
    for index in range(0, len(data), 8):
        first = int.from_bytes(data[index : index + 4], order)
        second = int.from_bytes(data[index + 4 : index + 8], order)
        s1 = (s1 + first + s2) & 0xFFFFFFFF
        s2 = (s2 + second + s1) & 0xFFFFFFFF
    return s1, s2


def header(
    page_size: int = 4096,
    *,
    magic: int = WAL_MAGIC,
    version: int = WAL_VERSION,
    salt: bytes = WAL_SALT,
) -> bytes:
    """A WAL header with a correct checksum for its own contents."""
    buf = bytearray(WAL_HEADER_BYTES)
    buf[0:4] = magic.to_bytes(4, "big")
    buf[4:8] = version.to_bytes(4, "big")
    buf[8:12] = page_size.to_bytes(4, "big")
    buf[12:16] = (1).to_bytes(4, "big")
    buf[16:24] = salt
    s1, s2 = checksum(bytes(buf[0:24]), 0, 0, big_endian_words=bool(magic & 1))
    buf[24:28] = s1.to_bytes(4, "big")
    buf[28:32] = s2.to_bytes(4, "big")
    return bytes(buf)


def build(
    frames: list[tuple[int, int]],
    *,
    page_size: int = 4096,
    magic: int = WAL_MAGIC,
    version: int = WAL_VERSION,
    salt: bytes = WAL_SALT,
    page_text: bytes | None = None,
    corrupt_frame: int | None = None,
) -> bytes:
    """A whole WAL from ``(page_number, db_pages_after_commit)`` frames.

    A frame whose second value is non-zero is a commit: bytes 4–8 of a frame
    header carry the database size in pages after that commit, and SQLite writes
    zero there for a frame that does not end a transaction.

    *corrupt_frame* flips a byte of that frame's stored checksum, which is how a
    torn write looks on disk: the frame's own contents are intact, so only a
    reader that verifies the checksum can tell.
    """
    big_endian_words = bool(magic & 1)
    raw_header = header(page_size, magic=magic, version=version, salt=salt)
    s1, s2 = checksum(raw_header[0:24], 0, 0, big_endian_words=big_endian_words)
    out = bytearray(raw_header)
    for index, (page_number, db_pages) in enumerate(frames):
        page = bytearray(page_size)
        if index == 0 and page_text:
            page[PAGE_TEXT_OFFSET : PAGE_TEXT_OFFSET + len(page_text)] = page_text
        frame = bytearray(WAL_FRAME_HEADER_BYTES)
        frame[0:4] = page_number.to_bytes(4, "big")
        frame[4:8] = db_pages.to_bytes(4, "big")
        frame[8:16] = salt
        s1, s2 = checksum(
            bytes(frame[0:8]) + bytes(page), s1, s2, big_endian_words=big_endian_words
        )
        frame[16:20] = s1.to_bytes(4, "big")
        frame[20:24] = s2.to_bytes(4, "big")
        if index == corrupt_frame:
            frame[16] ^= 0xFF
        out += frame
        out += page
    return bytes(out)


def frame_bytes(page_size: int = 4096) -> int:
    """How many bytes one frame occupies, header included."""
    return WAL_FRAME_HEADER_BYTES + page_size
