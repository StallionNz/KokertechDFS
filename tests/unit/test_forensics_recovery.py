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


def _database_with_url_pages(path: pathlib.Path, count: int) -> pathlib.Path:
    """One URL per page, so the fragment count is exactly *count*."""
    page_size = 4096
    header_page = _sqlite_header(page_size) + b"\x00" * (page_size - len(_sqlite_header(page_size)))
    pages = [header_page]
    for index in range(count):
        page = bytearray(page_size)
        url = f"https://example.com/{index:03d}".encode()
        page[300 : 300 + len(url)] = url
        pages.append(bytes(page))
    path.write_bytes(b"".join(pages))
    return path


def test_a_fragment_cap_says_it_was_reached(tmp_path: pathlib.Path) -> None:
    """CFTT SFT-03 (CA-11) asks for *all* recoverable rows.

    `--max-fragments` stops the scan and the summary reported a `fragment_count`
    equal to the cap with `truncated: false`, so a capped run was
    indistinguishable from a complete one. The cap in force and whether it bound
    are both in the summary now.
    """
    db = _database_with_url_pages(tmp_path / "many.db", 12)

    summary = recover_deleted_records(db, max_fragments=5)["summary"]

    assert summary["fragment_count"] == 5
    assert summary["max_fragments"] == 5
    assert summary["fragment_cap_reached"] is True
    assert summary["truncated"] is False, "the byte budget was not the limit"


def test_a_scan_that_reaches_the_end_is_not_reported_as_capped(
    tmp_path: pathlib.Path,
) -> None:
    db = _database_with_url_pages(tmp_path / "few.db", 3)

    summary = recover_deleted_records(db, max_fragments=50)["summary"]

    assert summary["fragment_count"] == 3
    assert summary["max_fragments"] == 50
    assert summary["fragment_cap_reached"] is False


def test_a_scan_that_ends_exactly_at_the_cap_is_not_capped(tmp_path: pathlib.Path) -> None:
    """Equality with the cap is not evidence of a cut: every source was read.

    The cap probe asks each source for one fragment past the cap, so "more
    remain" is observed rather than inferred from the count matching the limit.
    """
    db = _database_with_url_pages(tmp_path / "exact.db", 4)

    summary = recover_deleted_records(db, max_fragments=4)["summary"]

    assert summary["fragment_count"] == 4
    assert summary["fragment_cap_reached"] is False


def _wal_bytes(
    frames: list[tuple[int, int]], *, page_size: int = 4096, page_text: bytes | None = None
) -> bytes:
    """A WAL whose frames are ``(page_number, db_pages_after_commit)`` pairs.

    A frame whose second value is non-zero is a commit: bytes 4-8 of a frame
    header carry the database size in pages after that commit, and SQLite writes
    zero there for a frame that does not end a transaction.
    """
    out = bytearray(b"\x00" * 32)
    for index, (page_number, db_pages) in enumerate(frames):
        page = bytearray(page_size)
        if index == 0 and page_text:
            page[300 : 300 + len(page_text)] = page_text
        out += page_number.to_bytes(4, "big") + db_pages.to_bytes(4, "big") + b"\x00" * 16
        out += bytes(page)
    return bytes(out)


def _wal_with_one_frame(page_body: bytes, page_size: int = 4096) -> bytes:
    """A 32-byte WAL header and one frame whose page carries *page_body*."""
    return _wal_bytes([(1, 0)], page_size=page_size, page_text=page_body)


def test_the_summary_counts_the_sidecars_the_scan_read(tmp_path: pathlib.Path) -> None:
    """`size_bytes` and `scanned_bytes` describe the evidence, not one file.

    On CFTT's WAL action the summary said 4,096 bytes while the `-wal` held every
    recovered value, so `scanned_bytes` understated what had been read by two
    orders of magnitude — a reader taking it for "how much evidence was read" was
    wrong. Both figures now cover the database and each sidecar the scan opened.
    """
    db = tmp_path / "x.db"
    db.write_bytes(_sqlite_header())
    journal_body = b"\x00" * 512 + b"https://example.com/journal"
    journal = tmp_path / "x.db-journal"
    journal.write_bytes(journal_body.ljust(4096, b"\x00"))
    wal = tmp_path / "x.db-wal"
    wal.write_bytes(_wal_with_one_frame(b"https://example.com/wal"))

    out = recover_deleted_records(db, max_fragments=50)
    summary = out["summary"]

    assert summary["size_bytes"] == sum(path.stat().st_size for path in (db, journal, wal))
    assert summary["scanned_bytes"] == summary["size_bytes"]
    assert summary["truncated"] is False
    texts = [fragment["text"] for fragment in out["fragments"]]
    assert "https://example.com/wal" in texts, "the `-wal` was not read; the total proves nothing"
    assert "https://example.com/journal" in texts


def test_a_budget_cut_in_a_sidecar_truncates_the_totals(tmp_path: pathlib.Path) -> None:
    """A side file cut at the budget makes the run partial, and the totals say so.

    The budget applies to each evidence file, so the honest total is the sum of
    what each one was allowed to give: cutting the `-journal` in half must not
    leave `size_bytes` equal to `scanned_bytes` with `truncated: false`.
    """
    db = tmp_path / "x.db"
    db.write_bytes(_sqlite_header() + b"\x00" * (8192 - len(_sqlite_header())))
    (tmp_path / "x.db-journal").write_bytes(b"\x00" * 8192)

    summary = recover_deleted_records(db, max_bytes=4096)["summary"]

    assert summary["size_bytes"] == 16_384
    assert summary["scanned_bytes"] == 8_192
    assert summary["truncated"] is True
    assert summary["budget_bytes"] == 4096


def _wal_frames(payload: dict) -> list[dict]:
    return [source for source in payload["sources"] if source["source_kind"] == "wal-frame"]


def test_the_wal_transactions_are_reported_with_their_frame_ranges(
    tmp_path: pathlib.Path,
) -> None:
    """CFTT SFT-08 (AO-08) asks for the sequence of transactions, not the frames.

    A WAL frame header says whether the frame ends a transaction: bytes 4-8 carry
    the database size in pages after the commit, and are zero for a frame in the
    middle of one. Grouping on that marker turns the frame list into the
    transactions CFTT asks for, and a tail of frames with no commit marker is a
    transaction that never committed — reported as such, not folded into the last
    one.
    """
    db = tmp_path / "x.db"
    db.write_bytes(_sqlite_header())
    (tmp_path / "x.db-wal").write_bytes(
        _wal_bytes([(1, 0), (2, 0), (3, 3), (1, 0), (4, 4), (1, 0), (2, 0)])
    )

    payload = recover_deleted_records(db, max_fragments=10)
    page_size = 4096
    frame_bytes = 24 + page_size

    assert [
        (frame["commit"], frame["db_pages_after_commit"]) for frame in _wal_frames(payload)
    ] == [
        (False, 0),
        (False, 0),
        (True, 3),
        (False, 0),
        (True, 4),
        (False, 0),
        (False, 0),
    ]

    transactions = payload["wal_transactions"]
    assert [
        (txn["index"], txn["first_frame"], txn["last_frame"], txn["frame_count"], txn["committed"])
        for txn in transactions
    ] == [(0, 0, 2, 3, True), (1, 3, 4, 2, True), (2, 5, 6, 2, False)]
    assert [txn["db_pages_after_commit"] for txn in transactions] == [3, 4, 0]
    # A transaction's range is its frame data: from the first frame's page to the
    # end of the last frame's page, with each 24-byte frame header between them.
    first_data = 32 + 24
    assert transactions[0]["start_offset"] == first_data
    assert transactions[0]["end_offset"] == first_data + 2 * frame_bytes + page_size
    assert transactions[1]["start_offset"] == first_data + 3 * frame_bytes
    assert transactions[-1]["end_offset"] == first_data + 6 * frame_bytes + page_size
    assert payload["summary"]["wal_transaction_count"] == 3
    assert payload["summary"]["wal_committed_transaction_count"] == 2


def test_a_database_without_a_wal_reports_no_transactions(tmp_path: pathlib.Path) -> None:
    """The key is present and empty, so a reader never has to guess absence."""
    db = tmp_path / "plain.db"
    db.write_bytes(_sqlite_header())

    payload = recover_deleted_records(db, max_fragments=10)

    assert payload["wal_transactions"] == []
    assert payload["summary"]["wal_transaction_count"] == 0
    assert payload["summary"]["wal_committed_transaction_count"] == 0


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
