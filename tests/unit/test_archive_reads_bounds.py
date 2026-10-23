"""The bounded-read helper is the one control four APK readers depend on.

Its declared-size refusal is what keeps a hostile archive from sizing an
allocation, and the shared ceiling is declared once so the readers cannot drift
apart.
"""

from __future__ import annotations

import pathlib
import zipfile

import pytest

from dfs.modules.apk import secrets
from dfs.modules.apk._archive_reads import (
    MAX_ENTRY_BYTES,
    ArchiveEntryTooLarge,
    read_entry_capped,
    read_entry_prefix,
)


def _zip(path: pathlib.Path, payload: bytes) -> pathlib.Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("entry.bin", payload)
    return path


def test_an_entry_over_the_declared_ceiling_is_refused(tmp_path: pathlib.Path) -> None:
    apk = _zip(tmp_path / "a.apk", b"x" * 4096)
    with zipfile.ZipFile(apk) as archive:
        with pytest.raises(ArchiveEntryTooLarge, match="declares"):
            read_entry_capped(archive, "entry.bin", max_bytes=1024)


def test_an_entry_exactly_at_the_ceiling_is_read(tmp_path: pathlib.Path) -> None:
    apk = _zip(tmp_path / "a.apk", b"x" * 1024)
    with zipfile.ZipFile(apk) as archive:
        assert read_entry_capped(archive, "entry.bin", max_bytes=1024) == b"x" * 1024


def test_the_prefix_read_returns_at_most_the_limit(tmp_path: pathlib.Path) -> None:
    apk = _zip(tmp_path / "a.apk", b"abcdefghij")
    with zipfile.ZipFile(apk) as archive:
        assert read_entry_prefix(archive, "entry.bin", 4) == b"abcd"
        assert read_entry_prefix(archive, "entry.bin", 0) == b""
        assert read_entry_prefix(archive, "entry.bin", -1) == b""


def test_the_ceiling_has_a_single_source() -> None:
    from dfs.modules.apk import _code_signals

    assert secrets.MAX_ENTRY_BYTES == MAX_ENTRY_BYTES
    # The signal scan samples with the same ceiling; a second literal here was
    # how the number drifted apart again after the first dedupe.
    assert _code_signals._ENTRY_SCAN_BYTES is MAX_ENTRY_BYTES
