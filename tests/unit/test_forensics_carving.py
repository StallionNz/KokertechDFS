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
