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


def test_carve_refuses_an_image_over_the_ceiling(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A raw image was read whole before ``max_matches`` applied.

    Measured on a 256 MiB image: a 256 MiB peak, 1:1, so a 64 GiB image was a
    ``MemoryError`` rather than a refusal naming a limit.
    """
    from dfs.modules.forensics import carving as carving_mod
    from dfs.modules.forensics import recovery as recovery_mod

    image = tmp_path / "image.bin"
    image.write_bytes(b"\x00" * 8_192)
    monkeypatch.setattr(recovery_mod, "MAX_INPUT_BYTES", 4_096)

    with pytest.raises(recovery_mod.ForensicsInputError, match="8192 bytes") as raised:
        carving_mod.carve_deleted_files(image, tmp_path / "carved", source="image")

    assert "4096-byte" in str(raised.value)


def test_carve_reads_an_image_under_a_raised_ceiling(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The override reaches the scan, so a deliberate large image still carves."""
    from dfs.modules.forensics import carving as carving_mod
    from dfs.modules.forensics import recovery as recovery_mod

    image = tmp_path / "image.bin"
    image.write_bytes(b"\x00\x00" + b"\xff\xd8\xffhello" + b"\xff\xd9" + b"\x00")
    monkeypatch.setattr(recovery_mod, "MAX_INPUT_BYTES", 4)

    result = carving_mod.carve_deleted_files(
        image, tmp_path / "carved", source="image", max_bytes=64 * 1024
    )

    assert result["carved_count"] == 1
