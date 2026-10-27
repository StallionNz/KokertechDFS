"""An APK unpack writes within a bound, or reports that it did not.

An APK is untrusted input: a few kilobytes of central directory can declare
gigabytes of members. Path containment was already enforced; size was not, so a
crafted APK could fill the volume the case lives on.
"""

from __future__ import annotations

import pathlib
import zipfile

import pytest

from dfs.core.path_safety import MAX_EXTRACT_ENTRIES, safe_extract_zip


def _zip(path: pathlib.Path, members: dict[str, bytes]) -> pathlib.Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, payload in members.items():
            archive.writestr(name, payload)
    return path


def test_a_member_over_the_entry_ceiling_is_refused_before_it_is_written(
    tmp_path: pathlib.Path,
) -> None:
    apk = _zip(tmp_path / "bomb.apk", {"assets/big.bin": b"x" * 5000})
    out = tmp_path / "out"

    with zipfile.ZipFile(apk) as archive:
        with pytest.raises(ValueError, match="ceiling"):
            safe_extract_zip(archive, out, max_entry_bytes=1024)

    assert not (out / "assets" / "big.bin").exists()


def test_the_total_budget_stops_many_small_members(tmp_path: pathlib.Path) -> None:
    apk = _zip(
        tmp_path / "many.apk",
        {f"assets/f{i}.bin": b"y" * 400 for i in range(10)},
    )
    out = tmp_path / "out"

    with zipfile.ZipFile(apk) as archive:
        with pytest.raises(ValueError, match="budget"):
            safe_extract_zip(archive, out, max_total_bytes=1000)

    assert not (out / "assets" / "f9.bin").exists()


def test_member_count_ceiling_refuses_an_inode_flood(tmp_path: pathlib.Path) -> None:
    """Empty members cost no bytes, so the byte budgets cannot stop them.

    The refusal names the cap it hit, so a partial extraction can be told from
    one that simply ran out of members.
    """
    apk = _zip(tmp_path / "flood.apk", {f"assets/e{i}": b"" for i in range(6)})
    out = tmp_path / "out"

    with zipfile.ZipFile(apk) as archive:
        with pytest.raises(ValueError, match="5-member ceiling"):
            safe_extract_zip(archive, out, max_entries=5)

    assert not (out / "assets" / "e5").exists()


def test_member_count_at_the_ceiling_still_extracts(tmp_path: pathlib.Path) -> None:
    apk = _zip(tmp_path / "at-cap.apk", {f"assets/e{i}": b"" for i in range(5)})
    out = tmp_path / "out"

    with zipfile.ZipFile(apk) as archive:
        written = safe_extract_zip(archive, out, max_entries=5)

    assert len(written) == 5


def test_the_member_count_ceiling_is_a_named_constant() -> None:
    assert MAX_EXTRACT_ENTRIES == 100_000


def test_a_normal_apk_still_extracts_with_the_default_limits(tmp_path: pathlib.Path) -> None:
    apk = _zip(
        tmp_path / "normal.apk",
        {"classes.dex": b"dex\n035\x00", "assets/config.json": b"{}"},
    )
    out = tmp_path / "out"

    with zipfile.ZipFile(apk) as archive:
        written = safe_extract_zip(archive, out)

    assert len(written) == 2
    assert (out / "assets" / "config.json").read_bytes() == b"{}"
