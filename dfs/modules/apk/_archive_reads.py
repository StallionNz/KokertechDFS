"""Bounded reads of APK archive entries.

An APK is untrusted input: one deflated entry can expand to gigabytes from a few
kilobytes on disk. Every reader in this package that opens an entry goes through
here, so the ceiling is stated once and a reader added later inherits it.
"""

from __future__ import annotations

import zipfile

#: Ceiling for one decompressed entry. `dfs/modules/apk/secrets.py` keeps its own
#: module-level ``MAX_ENTRY_BYTES`` (tests monkeypatch it) at the same value; a
#: caller that wants its own bound passes it explicitly.
MAX_ENTRY_BYTES = 8 * 1024 * 1024


class ArchiveEntryTooLarge(ValueError):
    """An archive entry declared, or produced, more bytes than the ceiling allows."""


def read_entry_capped(
    archive: zipfile.ZipFile, name: str, *, max_bytes: int = MAX_ENTRY_BYTES
) -> bytes:
    """Return the decompressed bytes of *name*, or raise if it exceeds *max_bytes*.

    The declared size is checked first, so an entry that says it is a bomb is
    refused without allocating it. The read is then bounded to ``max_bytes + 1``
    so a header that understates the real size cannot become an unbounded
    allocation either.
    """
    declared = int(archive.getinfo(name).file_size or 0)
    if declared > max_bytes:
        raise ArchiveEntryTooLarge(
            f"{name} declares {declared} bytes, over the {max_bytes}-byte ceiling"
        )
    with archive.open(name) as handle:
        data = handle.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ArchiveEntryTooLarge(f"{name} exceeds the {max_bytes}-byte ceiling when read")
    return data


def read_entry_prefix(archive: zipfile.ZipFile, name: str, limit: int) -> bytes:
    """Return at most *limit* decompressed bytes of *name*.

    For readers that only ever look at the start of an entry — a DEX header is
    112 bytes — this is the honest read: it never allocates the whole entry, and
    it does not skip a large entry that would still be readable at its head.
    """
    if limit <= 0:
        return b""
    with archive.open(name) as handle:
        return handle.read(limit)
