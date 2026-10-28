import pathlib

import pytest

from dfs.modules.forensics.recovery import recover_deleted_records


def test_recover_deleted_records_scans_db_bytes(tmp_path: pathlib.Path) -> None:
    p = tmp_path / "x.db"
    header = bytearray(b"SQLite format 3\x00" + b"\x00" * (100 - 16))
    header[16:18] = (4096).to_bytes(2, "big")
    body = b"\x00" * 200 + b"https://example.com/x" + b"\x00" * 50
    p.write_bytes(bytes(header) + body)
    out = recover_deleted_records(p, max_fragments=20)
    texts = [f["text"] for f in out["fragments"]]
    assert "https://example.com/x" in texts
    assert out["summary"]["fragment_count"] >= 1
    assert out["summary"]["source_counts"]["main-db"] >= 1


def test_recover_deleted_records_walks_freelist_pages(tmp_path: pathlib.Path) -> None:
    p = tmp_path / "freelist.db"
    page_size = 4096
    header = bytearray(b"SQLite format 3\x00" + b"\x00" * (100 - 16))
    header[16:18] = page_size.to_bytes(2, "big")
    header[32:36] = (2).to_bytes(4, "big")
    header[36:40] = (2).to_bytes(4, "big")
    page2 = bytearray(page_size)
    page2[0:4] = (0).to_bytes(4, "big")
    page2[4:8] = (1).to_bytes(4, "big")
    page2[8:12] = (3).to_bytes(4, "big")
    page3 = bytearray(page_size)
    page3[32 : 32 + len(b"alice@example.com")] = b"alice@example.com"
    p.write_bytes(bytes(header) + b"\x00" * (page_size - len(header)) + bytes(page2) + bytes(page3))

    out = recover_deleted_records(p, max_fragments=20)

    assert len(out["page_analysis"]["freelist_pages"]) >= 2
    assert any(fragment["source_kind"] == "freelist-page" for fragment in out["fragments"])


def _sqlite_header(page_size: int = 4096) -> bytes:
    header = bytearray(b"SQLite format 3\x00" + b"\x00" * (100 - 16))
    header[16:18] = page_size.to_bytes(2, "big")
    return bytes(header)


def test_recovery_streams_the_database_instead_of_reading_it_whole(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The scanner's memory must not scale with the size of the evidence.

    Measured on the ``read_bytes()`` implementation: the peak equalled the input
    1:1 (256 MiB file, 256 MiB peak), so a multi-gigabyte database was a
    ``MemoryError``. Reading in fixed-size segments makes the peak independent of
    the file; a 4 MiB database is read with a 64 KiB window here.
    """
    import tracemalloc

    from dfs.modules.forensics import recovery as recovery_mod

    page_size = 4096
    url = b"https://example.com/hit"
    raw = bytearray(_sqlite_header(page_size) + b"\x00" * (4 * 1024 * 1024 - 100))
    raw[page_size + 64 : page_size + 64 + len(url)] = url
    db = tmp_path / "big.db"
    db.write_bytes(bytes(raw))
    monkeypatch.setattr(recovery_mod, "SCAN_CHUNK_BYTES", 64 * 1024)

    tracemalloc.start()
    try:
        out = recovery_mod.recover_deleted_records(db, max_fragments=50)
        _current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert url.decode() in [fragment["text"] for fragment in out["fragments"]]
    assert peak < 1024 * 1024, f"peak {peak} bytes for a {db.stat().st_size}-byte input"


def test_recovery_scans_only_the_budget_and_reports_truncation(
    tmp_path: pathlib.Path,
) -> None:
    """A partial scan must say it is partial, and still return what it saw.

    The scanner no longer refuses a large input — it streams it — so the limit is
    how much of the file to examine. Truncation is reported rather than silently
    returning the fragments of page one as if they were the whole database.
    """
    from dfs.modules.forensics import recovery as recovery_mod

    page_size = 4096
    url = b"https://example.com/late"
    first_page = _sqlite_header(page_size) + b"\x00" * (page_size - len(_sqlite_header(page_size)))
    second_page = bytearray(page_size)
    second_page[300 : 300 + len(url)] = url
    db = tmp_path / "two-pages.db"
    db.write_bytes(first_page + bytes(second_page))

    whole = recovery_mod.recover_deleted_records(db)
    assert url.decode() in [fragment["text"] for fragment in whole["fragments"]]
    assert whole["summary"]["truncated"] is False
    assert whole["summary"]["scanned_bytes"] == page_size * 2

    partial = recovery_mod.recover_deleted_records(db, max_bytes=page_size)
    assert partial["summary"]["truncated"] is True
    assert partial["summary"]["scanned_bytes"] == page_size
    assert partial["summary"]["size_bytes"] == page_size * 2, "the operator needs both numbers"
    assert url.decode() not in [fragment["text"] for fragment in partial["fragments"]]


def test_recovery_marks_a_journal_it_only_partly_read(tmp_path: pathlib.Path) -> None:
    """The side files obey the same budget, and each says when it was cut short."""
    from dfs.modules.forensics import recovery as recovery_mod

    db = tmp_path / "x.db"
    db.write_bytes(_sqlite_header())
    late = bytearray(8_192)
    late[6_000 : 6_000 + len(b"https://example.com/journal")] = b"https://example.com/journal"
    (tmp_path / "x.db-journal").write_bytes(bytes(late))

    out = recovery_mod.recover_deleted_records(db, max_bytes=4_096)

    journals = [s for s in out["sources"] if s["source_kind"] == "rollback-journal"]
    assert journals and journals[0]["truncated"] is True
    assert "https://example.com/journal" not in [f["text"] for f in out["fragments"]]
