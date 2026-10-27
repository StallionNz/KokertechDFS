import pathlib
import zipfile

import pytest

from dfs.core.case import case_output_path
from dfs.core.path_safety import (
    ensure_child_path,
    safe_extract_zip,
    validate_archive_member,
    validate_relative_component,
    validate_user_path_text,
)
from dfs.modules.apk._decompile_archive import (
    archive_inventory,
    output_directory_overview,
    unpack_archive,
)


def test_case_output_path_rejects_traversal_components(tmp_path: pathlib.Path) -> None:
    with pytest.raises(ValueError, match="area"):
        case_output_path(tmp_path, area="../derived", filename="artifact.json")
    with pytest.raises(ValueError, match="filename"):
        case_output_path(tmp_path, area="derived", filename="../artifact.json")


def test_path_safety_helpers_cover_error_branches(tmp_path: pathlib.Path) -> None:
    with pytest.raises(ValueError, match="empty"):
        validate_user_path_text("   ")
    with pytest.raises(ValueError, match="control characters"):
        validate_user_path_text("bad\npath")
    with pytest.raises(ValueError, match=r"cannot be '\.' or '\.\.'"):
        validate_relative_component("..", label="name")
    with pytest.raises(ValueError, match="separators"):
        validate_relative_component("nested/file", label="name")
    with pytest.raises(ValueError, match="escapes"):
        ensure_child_path(tmp_path, tmp_path.parent / "outside.txt")
    with pytest.raises(ValueError, match="Unsafe archive member"):
        validate_archive_member("/absolute.txt")
    with pytest.raises(ValueError, match="Unsafe archive member"):
        validate_archive_member("C:/windows.txt")


def test_archive_member_with_two_dots_inside_a_filename_is_not_traversal() -> None:
    """A legitimate asset named ``a..b.js`` must unpack.

    The traversal check is about *components*: ``..`` as a substring is an
    ordinary filename, and refusing it failed the whole unpack of an app that
    shipped one.
    """
    assert validate_archive_member("assets/a..b.js") == pathlib.PurePosixPath("assets/a..b.js")

    # ``a..`` used to be accepted as an ordinary name. Win32 normalises it to
    # ``a``, so it is now refused like any component that ends in a dot (SEC-6);
    # the collision is the point, not traversal.
    with pytest.raises(ValueError, match="ends with a dot or space"):
        validate_archive_member("a..")

    for traversal in ("../x", "a/../../x", "..", "a/.."):
        with pytest.raises(ValueError, match="Unsafe archive member"):
            validate_archive_member(traversal)


def test_windows_names_are_refused_in_archive_members() -> None:
    """Win32 opens these as devices, after containment has already agreed.

    ``ensure_child_path`` resolves ``assets/NUL`` under the output directory and
    accepts it; the device is chosen at *open* time, which is why the name has
    to be refused here rather than by the containment check.
    """
    for name in (
        "assets/NUL",
        "NUL",
        "assets/CON.txt",
        "assets/nul.txt",
        "assets/COM1",
        "assets/LPT9",
        "assets/PRN.tar.gz",
    ):
        with pytest.raises(ValueError, match="Windows device name"):
            validate_archive_member(name)


def test_windows_names_trailing_space_is_refused_not_stripped() -> None:
    """A trailing space is normalised away by Win32, so it must not survive here.

    ``assets/x `` and ``assets/x`` are one file, so the second member overwrites
    the first while the result lists both. The name used to be stripped before
    the component check ran, so the space was erased silently and the caller was
    handed the *other* member's path instead of a refusal.
    """
    for name in ("assets/x.", "assets/x ", "assets/evidence.", "x."):
        with pytest.raises(ValueError, match="ends with a dot or space"):
            validate_archive_member(name)

    # A dot inside a name, and a normal extension, still unpack: the check is
    # anchored to the component's end.
    assert validate_archive_member("assets/evidence.txt") == pathlib.PurePosixPath(
        "assets/evidence.txt"
    )
    assert validate_archive_member("assets/v1.2/notes.md") == pathlib.PurePosixPath(
        "assets/v1.2/notes.md"
    )


def test_safe_extract_zip_blocks_traversal_and_unpack_archive_extracts_expected_files(
    tmp_path: pathlib.Path,
) -> None:
    apk_path = tmp_path / "sample.apk"
    with zipfile.ZipFile(apk_path, "w") as archive:
        archive.writestr("classes.dex", b"dex")
        archive.writestr("assets/config.json", b"{}")
        archive.writestr("lib/arm64-v8a/libdemo.so", b"so")
        archive.writestr("empty/", b"")

    unpack_dir = tmp_path / "unpack"
    result = unpack_archive(apk_path, unpack_dir)
    overview = output_directory_overview(unpack_dir)
    inventory = archive_inventory(apk_path)

    assert result["status"] == "completed"
    assert result["extracted_path_count"] == 4
    assert (unpack_dir / "assets" / "config.json").read_text(encoding="utf-8") == "{}"
    assert (unpack_dir / "empty").is_dir()
    assert inventory["dex_count"] == 1
    assert inventory["native_library_count"] == 1
    assert overview["file_count"] == 3

    bad_apk = tmp_path / "bad.apk"
    with zipfile.ZipFile(bad_apk, "w") as archive:
        archive.writestr("../escape.txt", b"oops")

    with zipfile.ZipFile(bad_apk, "r") as archive:
        with pytest.raises(ValueError, match="Unsafe archive member"):
            safe_extract_zip(archive, tmp_path / "bad-out")

    assert not (tmp_path / "escape.txt").exists()
