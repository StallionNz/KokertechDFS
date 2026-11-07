import pathlib

import pytest

from dfs.modules.forensics.recovery import recover_deleted_records
from tests.fixtures import sqlite_wal as wal_fixture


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

    Built by ``tests.fixtures.sqlite_wal``, which writes the magic, version, page
    size, salts and both checksums a real WAL carries. The previous fixture was 32
    zero bytes and frame-shaped noise, so it could not tell a validating reader
    from one that parses anything named ``-wal``.
    """
    return wal_fixture.build(frames, page_size=page_size, page_text=page_text)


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


def test_a_file_named_wal_without_the_magic_reports_no_transactions(
    tmp_path: pathlib.Path,
) -> None:
    """A ``-wal`` that never says it is a WAL is not a source of transactions.

    The reader took any 32-byte prefix as a header, so a stale WAL from another
    database, a text file or a torn write was walked as frames and reported as
    `wal_transaction_count` — transactions the tool never observed.
    """
    db = tmp_path / "x.db"
    db.write_bytes(_sqlite_header())
    raw = bytearray(wal_fixture.build([(1, 0), (2, 2), (3, 3)]))
    raw[0:4] = b"\x00\x00\x00\x00"
    (tmp_path / "x.db-wal").write_bytes(bytes(raw))

    payload = recover_deleted_records(db, max_fragments=10)

    assert payload["wal_transactions"] == []
    assert payload["summary"]["wal_transaction_count"] == 0
    assert payload["summary"]["wal_committed_transaction_count"] == 0
    assert payload["summary"]["wal_status"] == "failed"
    assert "magic" in payload["summary"]["wal_error"]
    assert _wal_frames(payload) == []


def test_a_wal_with_the_wrong_format_version_is_refused(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "x.db"
    db.write_bytes(_sqlite_header())
    (tmp_path / "x.db-wal").write_bytes(
        wal_fixture.build([(1, 1)], version=wal_fixture.WAL_VERSION - 1)
    )

    summary = recover_deleted_records(db, max_fragments=10)["summary"]

    assert summary["wal_status"] == "failed"
    assert summary["wal_transaction_count"] == 0
    assert "version" in summary["wal_error"]


def test_a_wal_page_size_that_is_not_a_power_of_two_is_refused(tmp_path: pathlib.Path) -> None:
    """Page arithmetic on a nonsense size is an invented layout, not a reading."""
    db = tmp_path / "x.db"
    db.write_bytes(_sqlite_header())
    (tmp_path / "x.db-wal").write_bytes(wal_fixture.build([(1, 1)], page_size=1000))

    summary = recover_deleted_records(db, max_fragments=10)["summary"]

    assert summary["wal_status"] == "failed"
    assert "page size" in summary["wal_error"]
    assert summary["wal_transaction_count"] == 0


def test_a_wal_whose_checksums_use_the_big_endian_magic_is_read(
    tmp_path: pathlib.Path,
) -> None:
    """Both magic values are real: the low bit selects the checksum word order.

    Accepting only the little-endian variant would reject valid evidence written
    on a big-endian platform, so each has a fixture.
    """
    db = tmp_path / "x.db"
    db.write_bytes(_sqlite_header())
    (tmp_path / "x.db-wal").write_bytes(
        wal_fixture.build(
            [(1, 0), (2, 2)], magic=wal_fixture.WAL_MAGIC_BIG_ENDIAN, page_text=b"https://e/x"
        )
    )

    payload = recover_deleted_records(db, max_fragments=10)

    assert payload["summary"]["wal_status"] == "ok"
    assert payload["summary"]["wal_committed_transaction_count"] == 1
    assert len(_wal_frames(payload)) == 2


def test_a_torn_frame_stops_the_walk_and_keeps_the_transactions_before_it(
    tmp_path: pathlib.Path,
) -> None:
    """A checksum failure is the end of the log, not the end of the evidence.

    SQLite stops reading at the first frame whose checksum does not match. The
    committed transactions before it are still evidence, so they are kept and the
    walk says where it stopped and how many frames it did not read.
    """
    db = tmp_path / "x.db"
    db.write_bytes(_sqlite_header())
    (tmp_path / "x.db-wal").write_bytes(
        wal_fixture.build([(1, 0), (2, 2), (3, 0), (4, 4)], corrupt_frame=2)
    )

    payload = recover_deleted_records(db, max_fragments=10)
    summary = payload["summary"]

    assert [txn["committed"] for txn in payload["wal_transactions"]] == [True]
    assert summary["wal_status"] == "partial"
    assert summary["wal_parse_stopped_at_frame"] == 2
    assert summary["wal_rejected_frames"] == 2, "both unread frames are reported"
    assert summary["wal_transaction_count"] == 1
    assert "checksum" in summary["wal_error"]


def test_a_headerless_database_is_recovered_through_its_wal(tmp_path: pathlib.Path) -> None:
    """The sidecars are exactly what survives a hard stop or an overwritten page 1.

    The reader returned "Not a SQLite database" before it asked for the ``-wal``,
    so the one case the sidecars exist for was refused — and that return had no
    ``summary`` at all, so a caller reading it crashed on the path that most
    needed a clear answer.
    """
    db = tmp_path / "headless.db"
    db.write_bytes(b"\x00" * 4096)
    (tmp_path / "headless.db-wal").write_bytes(
        wal_fixture.build([(1, 1)], page_size=512, page_text=b"https://example.com/wal-recovered")
    )
    reference = tmp_path / "reference.db"
    reference.write_bytes(_sqlite_header())

    payload = recover_deleted_records(db, max_fragments=10)

    assert payload.get("error") is None
    assert payload["summary"]["header_unreadable"] is True
    assert payload["summary"]["page_size"] == 512, "the WAL's own page size was used"
    assert "https://example.com/wal-recovered" in [f["text"] for f in payload["fragments"]]
    assert set(payload["summary"]) == set(recover_deleted_records(reference)["summary"])


def test_a_readable_database_does_not_claim_an_unreadable_header(
    tmp_path: pathlib.Path,
) -> None:
    db = tmp_path / "plain.db"
    db.write_bytes(_sqlite_header())

    summary = recover_deleted_records(db, max_fragments=10)["summary"]

    assert summary["header_unreadable"] is False
    assert summary["wal_status"] == "absent"
    assert summary["wal_error"] is None
    assert summary["wal_parse_stopped_at_frame"] is None
    assert summary["wal_rejected_frames"] == 0


def _framed_journal(
    page_image: bytes,
    *,
    page_size: int = 4096,
    checksum: bytes = b"1[J\x00",
    zeroed: bool = False,
) -> bytes:
    """One record of a real rollback journal: header sector, then the record.

    The fields are the ones SQLite writes — magic, record count, nonce, original
    page count, sector size, page size. With ``zeroed`` the first twenty bytes are
    cleared and the record count left at zero, which is exactly what a clean
    PERSIST commit leaves behind; the sector and page sizes survive it.
    """
    header = bytearray(28)
    header[0:8] = b"\xd9\xd5\x05\xf9\x20\xa1\x63\xd7"
    header[8:12] = (1).to_bytes(4, "big")
    header[12:16] = (0x1234).to_bytes(4, "big")
    header[16:20] = (2).to_bytes(4, "big")
    header[20:24] = page_size.to_bytes(4, "big")
    header[24:28] = page_size.to_bytes(4, "big")
    if zeroed:
        header[0:20] = b"\x00" * 20
    record = (1).to_bytes(4, "big") + page_image.ljust(page_size, b"\x00") + checksum
    return bytes(header).ljust(page_size, b"\x00") + record


def test_a_journal_page_image_does_not_absorb_its_record_checksum(tmp_path: pathlib.Path) -> None:
    """A carved URL must not gain a trailing character from the journal's framing.

    This is the CFTT SFT-03 flake, pinned deterministically. The journal's page
    image ends with a recovered URL, and the next five bytes in the file are the
    record's page number and checksum. SQLite seeds that checksum from a random
    header nonce, so under the old raw byte scan the carved value was
    ``https://cftt.example/deleted/103`` on some runs and
    ``https://cftt.example/deleted/1031[J`` on others — the same evidence, a
    different identity, so the conformance case failed about once in twenty runs.

    The URL here ends on the page image's last byte and the checksum is printable
    on purpose: without record framing the run continues into it.
    """
    url = b"https://cftt.example/deleted/103"
    page_size = 4096
    db = tmp_path / "framed.db"
    db.write_bytes(_sqlite_header(page_size))
    (tmp_path / "framed.db-journal").write_bytes(
        _framed_journal(b"\x00" * (page_size - len(url)) + url, page_size=page_size)
    )

    out = recover_deleted_records(db, max_fragments=50)
    texts = [fragment["text"] for fragment in out["fragments"]]

    assert url.decode() in texts
    assert not any("1031" in text for text in texts), texts[:5]
    assert not any("[J" in text for text in texts), "the record checksum was carved as evidence"
    assert out["summary"]["source_counts"]["rollback-journal"] >= 1


def test_a_journal_zeroed_by_a_clean_commit_is_still_framed(tmp_path: pathlib.Path) -> None:
    """The real CFTT fixture's journal: magic and count zeroed, framing intact.

    A clean PERSIST commit clears the magic, record count, nonce and original page
    count but leaves the sector and page sizes, so the records are still there and
    still aligned — the count is a bound, not the shape. Bailing out to a raw scan
    on a zeroed magic is what kept the SFT-03 flake alive after the framing was
    added, because the conformance fixture's journal is exactly this shape
    (measured: first 20 bytes zero, sector 512, page 4096, five records, 21,032
    bytes).
    """
    url = b"https://cftt.example/deleted/103"
    page_size = 4096
    db = tmp_path / "zeroed.db"
    db.write_bytes(_sqlite_header(page_size))
    (tmp_path / "zeroed.db-journal").write_bytes(
        _framed_journal(b"\x00" * (page_size - len(url)) + url, page_size=page_size, zeroed=True)
    )

    out = recover_deleted_records(db, max_fragments=50)
    texts = [fragment["text"] for fragment in out["fragments"]]

    assert url.decode() in texts
    assert not any("[J" in text for text in texts), "the record checksum was carved as evidence"
    assert out["summary"]["source_counts"]["rollback-journal"] >= 1


def test_a_journal_with_no_framing_at_all_is_scanned_as_bytes(tmp_path: pathlib.Path) -> None:
    """Without a usable header the file is still read, just unframed.

    This is the documented limitation of the framing fix: a journal with no sector
    or page size has no alignment to trust, and refusing it would throw away the
    page images it holds, so it is scanned whole. The test keeps that fallback from
    being deleted in a future tidy-up.
    """
    db = tmp_path / "unframed.db"
    db.write_bytes(_sqlite_header())
    (tmp_path / "unframed.db-journal").write_bytes(
        (b"\x00" * 512 + b"https://example.com/unframed").ljust(4096, b"\x00")
    )

    out = recover_deleted_records(db, max_fragments=50)
    texts = [fragment["text"] for fragment in out["fragments"]]

    assert "https://example.com/unframed" in texts
    assert out["summary"]["source_counts"]["rollback-journal"] >= 1
