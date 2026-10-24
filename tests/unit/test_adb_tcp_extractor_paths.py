"""Focused coverage for ADB-TCP DataExtractor branches."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

from dfs.core.process_runner import ProcessResult
from dfs.modules.exploitation.adb_tcp.extractor import (
    DataExtractor,
    ExtractionStatus,
    ExtractionType,
)


def test_directory_totals_and_checksum(tmp_path: Path) -> None:
    """Directory totals count files and bytes, and checksums are stable."""
    (tmp_path / "a.txt").write_text("abc")
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "b.bin").write_bytes(b"12345")
    extractor = DataExtractor(output_dir=tmp_path)

    assert extractor._directory_totals(tmp_path) == (2, 8)
    assert len(extractor._calculate_checksum(tmp_path / "a.txt")) == 64


def test_logical_and_filesystem_extraction_accumulate_totals(tmp_path: Path) -> None:
    """Successful pulled directories contribute file and byte totals."""
    extractor = DataExtractor(output_dir=tmp_path)

    def pull(_target: str, _remote: str, local: Path) -> tuple[bool, Path]:
        local.mkdir(parents=True, exist_ok=True)
        (local / "artifact").write_bytes(b"data")
        return True, local

    with patch.object(extractor, "pull_directory", side_effect=pull):
        logical = extractor.extract("device", ExtractionType.LOGICAL)
        filesystem = extractor.extract("device", ExtractionType.FILE_SYSTEM, paths=["/data"])

    assert logical.status == ExtractionStatus.COMPLETED
    assert logical.total_files == 2
    assert logical.total_bytes == 8
    assert filesystem.total_files == 1
    assert filesystem.total_bytes == 4


def _adb_pull_writing(content: bytes, returncode: int) -> Any:
    """Model an adb invocation: write the payload into its destination argument."""

    def run(cmd: list[str], **_kwargs: Any) -> ProcessResult:
        if "pull" in cmd:
            destination = Path(cmd[-1])
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
        return ProcessResult(tuple(cmd), returncode, "", "adb: error: failed to copy")

    return run


def test_a_failed_pull_file_leaves_no_truncated_image(tmp_path: Path) -> None:
    """A pulled image used to stay at its destination even when adb failed.

    The physical path counted whatever sat at ``<partition>.img`` by existence,
    so a transfer that died halfway became a partition in the result.
    """
    extractor = DataExtractor(output_dir=tmp_path)
    destination = tmp_path / "images" / "data.img"

    with patch(
        "dfs.modules.exploitation.adb_tcp.extractor.run_process",
        side_effect=_adb_pull_writing(b"half an image", returncode=1),
    ):
        success, local_path = extractor.pull_file("device", "/sdcard/data.img", destination)

    assert success is False
    assert local_path is None
    assert not destination.exists()
    assert list(destination.parent.iterdir()) == []


def test_a_completed_pull_file_publishes_the_image(tmp_path: Path) -> None:
    """The destination appears only after a finished transfer."""
    extractor = DataExtractor(output_dir=tmp_path)
    destination = tmp_path / "images" / "data.img"

    with patch(
        "dfs.modules.exploitation.adb_tcp.extractor.run_process",
        side_effect=_adb_pull_writing(b"a whole image", returncode=0),
    ):
        success, local_path = extractor.pull_file("device", "/sdcard/data.img", destination)

    assert success is True
    assert local_path == destination
    assert destination.read_bytes() == b"a whole image"
    assert sorted(path.name for path in destination.parent.iterdir()) == ["data.img"]


def test_a_failed_partition_pull_is_not_counted(tmp_path: Path) -> None:
    """The result counts what the pull reported, not what is on disk."""
    extractor = DataExtractor(output_dir=tmp_path)

    def stale_file(_target: str, _remote: str, local: Path) -> tuple[bool, None]:
        # A file from an earlier attempt, which this pull did not produce.
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(b"stale")
        return False, None

    with (
        patch(
            "dfs.modules.exploitation.adb_tcp.extractor.run_process",
            return_value=ProcessResult(("adb",), 0, "uid=0(root)", ""),
        ),
        patch.object(extractor, "pull_file", side_effect=stale_file),
    ):
        result = extractor.extract("device", ExtractionType.PHYSICAL)

    assert result.total_files == 0
    assert result.total_bytes == 0


def test_physical_extraction_requires_root(tmp_path: Path) -> None:
    """Physical extraction refuses non-root devices without pulling images."""
    extractor = DataExtractor(output_dir=tmp_path)
    with patch("dfs.modules.exploitation.adb_tcp.extractor.run_process") as run:
        run.return_value = ProcessResult(("adb",), 0, "uid=2000(shell)", "")
        result = extractor.extract("device", ExtractionType.PHYSICAL)
    assert result.status == ExtractionStatus.COMPLETED
    assert result.error == "Physical extraction requires root access"


def test_package_extraction_and_missing_packages(tmp_path: Path) -> None:
    """Package extraction handles APK/data pulls and missing package input."""
    extractor = DataExtractor(output_dir=tmp_path)
    apk_path = tmp_path / "app.apk"
    apk_path.write_bytes(b"apk")
    with (
        patch.object(
            extractor,
            "_get_package_info",
            return_value={"sourceDir": "/system/app/app.apk", "dataDir": "/data/data/app"},
        ),
        patch.object(extractor, "pull_file", return_value=(True, apk_path)),
        patch.object(extractor, "pull_directory", return_value=(False, None)),
    ):
        result = extractor.extract("device", ExtractionType.PACKAGE, packages=["app"])
        missing = extractor.extract("device", ExtractionType.PACKAGE)

    assert result.output_path is not None
    assert result.total_files == 1
    assert missing.error == "No packages specified for extraction"


def test_backup_and_package_info_parsing(tmp_path: Path) -> None:
    """Backup output and package metadata are parsed without a device."""
    extractor = DataExtractor(output_dir=tmp_path)
    backup = tmp_path / "backup.ab"

    def run_backup(*_args: object, **kwargs: object) -> ProcessResult:
        command = kwargs.get("args", _args[0] if _args else [])
        command = [str(value) for value in command]
        if "-f" in command:
            backup_path = Path(command[command.index("-f") + 1])
            backup_path.write_bytes(b"backup")
        return ProcessResult(tuple(command), 0, "", "")

    with patch("dfs.modules.exploitation.adb_tcp.extractor.run_process", side_effect=run_backup):
        result = extractor.extract("device", ExtractionType.BACKUP, packages=["app"])
    assert result.total_files == 1
    assert result.metadata["requires_user_confirmation"] is True

    metadata = ProcessResult(
        ("adb",),
        0,
        (
            "versionName=1.2\nversionCode=7\ndataDir=/data/data/app "
            "sourceDir=/system/app/app.apk\nflags=SYSTEM DEBUGGABLE\n"
        ),
        "",
    )
    with patch("dfs.modules.exploitation.adb_tcp.extractor.run_process", return_value=metadata):
        info = extractor._get_package_info("device", "app")
    assert info["versionCode"] == 7
    assert info["isSystem"] is True
    assert info["debuggable"] is True


def test_list_packages_skips_malformed_lines(tmp_path: Path) -> None:
    """Package listing ignores malformed entries and reports subprocess errors."""
    extractor = DataExtractor(output_dir=tmp_path)
    response = ProcessResult(("adb",), 0, "bad\npackage:/a.apk=app\npackage:malformed\n", "")
    with (
        patch("dfs.modules.exploitation.adb_tcp.extractor.run_process", return_value=response),
        patch.object(extractor, "_get_package_info", return_value={}),
    ):
        packages = extractor.list_packages("device")
    assert [package.package_name for package in packages] == ["app"]

    with patch(
        "dfs.modules.exploitation.adb_tcp.extractor.run_process",
        side_effect=RuntimeError("adb unavailable"),
    ):
        assert extractor.list_packages("device") == []


def _adb_pull_directory(files: dict[str, bytes], returncode: int) -> Any:
    """Model ``adb pull <dir> <destination>``: write a tree into the destination."""

    def run(cmd: list[str], **_kwargs: Any) -> ProcessResult:
        if "pull" in cmd:
            destination = Path(cmd[-1])
            destination.mkdir(parents=True, exist_ok=True)
            for name, content in files.items():
                target = destination / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
        return ProcessResult(tuple(cmd), returncode, "", "adb: error: failed to copy")

    return run


def test_a_failed_directory_pull_leaves_no_partial_tree(tmp_path: Path) -> None:
    """An interrupted directory pull must not leave a tree at the destination.

    ``pull_file`` publishes a ``.part`` only on success; ``pull_directory``
    handed adb the final path, so the caller counted whatever half-arrived.
    """
    extractor = DataExtractor(output_dir=tmp_path)
    destination = tmp_path / "fs" / "sdcard"

    with patch(
        "dfs.modules.exploitation.adb_tcp.extractor.run_process",
        side_effect=_adb_pull_directory({"a.txt": b"half a tree"}, returncode=1),
    ):
        success, local_path = extractor.pull_directory("device", "/sdcard/", destination)

    assert success is False
    assert local_path is None
    assert not destination.exists()
    assert list(destination.parent.iterdir()) == []


def test_a_completed_directory_pull_publishes_the_tree(tmp_path: Path) -> None:
    """The destination appears only after a finished directory transfer."""
    extractor = DataExtractor(output_dir=tmp_path)
    destination = tmp_path / "fs" / "sdcard"

    with patch(
        "dfs.modules.exploitation.adb_tcp.extractor.run_process",
        side_effect=_adb_pull_directory(
            {"a.txt": b"a whole tree", "nested/b.bin": b"payload"}, returncode=0
        ),
    ):
        success, local_path = extractor.pull_directory("device", "/sdcard/", destination)

    assert success is True
    assert local_path == destination
    assert (destination / "a.txt").read_bytes() == b"a whole tree"
    assert (destination / "nested" / "b.bin").read_bytes() == b"payload"
    assert sorted(path.name for path in destination.parent.iterdir()) == ["sdcard"]


def test_a_publish_failure_removes_the_partial_tree(tmp_path: Path) -> None:
    """When the rename fails, the finished transfer is not left as a ``.part``."""
    extractor = DataExtractor(output_dir=tmp_path)
    destination = tmp_path / "fs" / "sdcard"

    with (
        patch(
            "dfs.modules.exploitation.adb_tcp.extractor.run_process",
            side_effect=_adb_pull_directory({"a.txt": b"a whole tree"}, returncode=0),
        ),
        patch(
            "dfs.modules.exploitation.adb_tcp.extractor.os.replace",
            side_effect=OSError("destination busy"),
        ),
    ):
        success, local_path = extractor.pull_directory("device", "/sdcard/", destination)

    assert success is False
    assert local_path is None
    assert not destination.exists()
    assert list(destination.parent.iterdir()) == []
