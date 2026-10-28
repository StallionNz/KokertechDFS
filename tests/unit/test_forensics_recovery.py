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


def test_recovery_refuses_an_input_over_the_ceiling_without_reading_it(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The whole file was allocated before ``max_fragments`` could apply.

    Measured on a 256 MiB input: a 256 MiB peak, 1:1. A 4 GiB image was a 4 GiB
    allocation and a ``MemoryError`` that named nothing, so the size is checked
    before the read and the refusal says what it found.
    """
    from dfs.modules.forensics import recovery as recovery_mod

    p = tmp_path / "big.db"
    p.write_bytes(_sqlite_header() + b"\x00" * 4_000)
    monkeypatch.setattr(recovery_mod, "MAX_INPUT_BYTES", 2_048)

    def _refuse_read(self: pathlib.Path) -> bytes:
        raise AssertionError("the size must be checked before the file is read")

    monkeypatch.setattr(pathlib.Path, "read_bytes", _refuse_read)

    with pytest.raises(recovery_mod.ForensicsInputError) as raised:
        recovery_mod.recover_deleted_records(p)

    message = str(raised.value)
    assert "4100 bytes" in message
    assert "2048-byte" in message


def test_recovery_reads_an_input_under_a_raised_ceiling(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A deliberate large run stays possible: the ceiling is a parameter."""
    from dfs.modules.forensics import recovery as recovery_mod

    p = tmp_path / "x.db"
    p.write_bytes(_sqlite_header() + b"\x00" * 4_000)
    monkeypatch.setattr(recovery_mod, "MAX_INPUT_BYTES", 2_048)

    out = recovery_mod.recover_deleted_records(p, max_bytes=64 * 1024)

    assert out["summary"]["page_size"] == 4096
    assert out["summary"]["fragment_count"] == 0


def test_recovery_bounds_the_journal_it_reads_beside_the_db(tmp_path: pathlib.Path) -> None:
    """The rollback journal and the WAL are read whole too, on the same path."""
    from dfs.modules.forensics import recovery as recovery_mod

    db = tmp_path / "x.db"
    db.write_bytes(_sqlite_header())
    (tmp_path / "x.db-journal").write_bytes(b"\x00" * 8_192)

    with pytest.raises(recovery_mod.ForensicsInputError, match="journal"):
        recovery_mod.recover_deleted_records(db, max_bytes=4_096)
