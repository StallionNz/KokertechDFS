import pathlib

import pytest

from dfs.modules.forensics.carving import carve_deleted_files


def test_carve_deleted_files_from_raw_image(tmp_path: pathlib.Path) -> None:
    image = tmp_path / "image.bin"
    image.write_bytes(b"\x00\x00" + b"\xff\xd8\xffhello" + b"\xff\xd9" + b"\x00")

    output_dir = tmp_path / "carved"
    result = carve_deleted_files(image, output_dir, source="image", max_matches=5)

    assert result["carved_count"] == 1
    assert pathlib.Path(result["carved"][0]["path"]).exists()
    assert result["carved"][0]["source_kind"] == "raw-image"


def test_carve_deleted_files_uses_sqlite_sources(tmp_path: pathlib.Path) -> None:
    page_size = 4096
    db = tmp_path / "x.db"
    header = bytearray(b"SQLite format 3\x00" + b"\x00" * (100 - 16))
    header[16:18] = page_size.to_bytes(2, "big")
    body = b"\x00" * 100 + b"%PDF-1.7 demo%%EOF"
    db.write_bytes(bytes(header) + body)

    result = carve_deleted_files(db, tmp_path / "carved-sqlite", source="sqlite", max_matches=5)

    assert result["sources"][0]["source_kind"] == "main-db"
    assert result["carved_count"] >= 1


def test_carve_streams_the_image_instead_of_reading_it_whole(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Carving memory must not scale with the image.

    Measured on the ``read_bytes()`` implementation: a 256 MiB image peaked at
    256 MiB, 1:1, so a 64 GiB image was a ``MemoryError``. Streamed, a 4 MiB image
    is carved through a 64 KiB window here.
    """
    import tracemalloc

    from dfs.modules.forensics import carving as carving_mod

    payload = bytearray(4 * 1024 * 1024)
    hit = b"\xff\xd8\xff" + b"carved evidence" + b"\xff\xd9"
    payload[3 * 1024 * 1024 : 3 * 1024 * 1024 + len(hit)] = hit
    image = tmp_path / "image.bin"
    image.write_bytes(bytes(payload))
    monkeypatch.setattr(carving_mod, "SCAN_CHUNK_BYTES", 64 * 1024)

    tracemalloc.start()
    try:
        result = carving_mod.carve_deleted_files(image, tmp_path / "carved", source="image")
        _current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert result["carved_count"] == 1
    assert result["carved"][0]["offset"] == 3 * 1024 * 1024
    assert peak < 1024 * 1024, f"peak {peak} bytes for a {image.stat().st_size}-byte image"


def _image_with_a_three_mebibyte_carve(tmp_path: pathlib.Path) -> pathlib.Path:
    """An image whose JPEG spans 3 MiB, so the copy takes several blocks."""
    payload = bytearray(4 * 1024 * 1024)
    payload[0:3] = b"\xff\xd8\xff"
    payload[3 * 1024 * 1024 : 3 * 1024 * 1024 + 2] = b"\xff\xd9"
    image = tmp_path / "image.bin"
    image.write_bytes(bytes(payload))
    return image


def _fail_copy_reads(carving_mod, monkeypatch, failure):
    """Make copy-sized reads fail; the search windows keep reaching the file.

    The copy reads exactly ``COPY_CHUNK_BYTES`` at a time while a search window is
    ``SCAN_CHUNK_BYTES`` wide, so keying on the length leaves the signature scan
    untouched and fails the write specifically.
    """
    block = carving_mod.COPY_CHUNK_BYTES
    original = carving_mod._InputReader.read_at

    def read_at(self, offset, length):
        if length == block and failure(self, offset, length):
            return b""
        return original(self, offset, length)

    monkeypatch.setattr(carving_mod._InputReader, "read_at", read_at)


def test_a_carve_that_fails_mid_copy_publishes_nothing(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A half-written carve must not appear at the artifact path.

    The region used to be written in place, so a read that failed on the third
    block left ``carved_000_jpg.jpg`` at 1 MiB of a 3 MiB match with nothing in
    the result to say it was short — a truncated file that reads as evidence.
    """
    from dfs.modules.forensics import carving as carving_mod

    image = _image_with_a_three_mebibyte_carve(tmp_path)
    block = 256 * 1024
    monkeypatch.setattr(carving_mod, "COPY_CHUNK_BYTES", block)
    original = carving_mod._InputReader.read_at
    copies = {"n": 0}

    def read_at(self, offset, length):
        if length == block:
            copies["n"] += 1
            if copies["n"] > 2:
                raise OSError("simulated read failure during the carve")
        return original(self, offset, length)

    monkeypatch.setattr(carving_mod._InputReader, "read_at", read_at)
    output_dir = tmp_path / "carved"

    with pytest.raises(OSError, match="simulated read failure"):
        carving_mod.carve_deleted_files(image, output_dir, source="image")

    assert list(output_dir.iterdir()) == [], "a partial carve was published"


def test_a_short_carve_is_named_not_reported_as_smaller(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A read that comes back short is a failure, not a smaller artifact."""
    from dfs.modules.forensics import carving as carving_mod

    image = _image_with_a_three_mebibyte_carve(tmp_path)
    monkeypatch.setattr(carving_mod, "COPY_CHUNK_BYTES", 256 * 1024)

    def short_read(self, offset, length) -> bool:
        return offset > 0

    _fail_copy_reads(carving_mod, monkeypatch, short_read)
    output_dir = tmp_path / "carved"

    with pytest.raises(carving_mod.CarveError) as raised:
        carving_mod.carve_deleted_files(image, output_dir, source="image")

    message = str(raised.value)
    assert "carved_000_jpg.jpg" in message
    # The region runs from the header at 0 through the footer ending at 3 MiB + 2.
    assert "expected 3145730" in message, "the message must say how many bytes were expected"
    assert "262144" in message, "and how many it got"
    assert list(output_dir.iterdir()) == []


def test_each_carve_publishes_independently(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One failed match must not discard the matches already carved."""
    from dfs.modules.forensics import carving as carving_mod

    payload = bytearray(4 * 1024 * 1024)
    first = b"\xff\xd8\xfffirst\xff\xd9"
    payload[0 : len(first)] = first
    payload[2 * 1024 * 1024 : 2 * 1024 * 1024 + 3] = b"\xff\xd8\xff"
    payload[3 * 1024 * 1024 : 3 * 1024 * 1024 + 2] = b"\xff\xd9"
    image = tmp_path / "image.bin"
    image.write_bytes(bytes(payload))
    monkeypatch.setattr(carving_mod, "COPY_CHUNK_BYTES", 256 * 1024)

    def short_read(self, offset, length) -> bool:
        return offset >= 2 * 1024 * 1024

    _fail_copy_reads(carving_mod, monkeypatch, short_read)
    output_dir = tmp_path / "carved"

    with pytest.raises(carving_mod.CarveError):
        carving_mod.carve_deleted_files(image, output_dir, source="image")

    published = sorted(path.name for path in output_dir.iterdir())
    assert published == ["carved_000_jpg.jpg"]
    assert (output_dir / "carved_000_jpg.jpg").read_bytes() == first


def test_carve_stops_at_the_budget_and_reports_truncation(tmp_path: pathlib.Path) -> None:
    """A signature past the budget is outside the scan, and the result says so."""
    from dfs.modules.forensics import carving as carving_mod

    payload = bytearray(8_192)
    payload[6_000 : 6_000 + len(b"\xff\xd8\xfflate\xff\xd9")] = b"\xff\xd8\xfflate\xff\xd9"
    image = tmp_path / "image.bin"
    image.write_bytes(bytes(payload))

    result = carving_mod.carve_deleted_files(
        image, tmp_path / "carved", source="image", max_bytes=4_096
    )

    assert result["carved_count"] == 0
    assert result["truncated"] is True
    assert result["scanned_bytes"] == 4_096

    whole = carving_mod.carve_deleted_files(image, tmp_path / "carved-all", source="image")
    assert whole["carved_count"] == 1
    assert whole["truncated"] is False
