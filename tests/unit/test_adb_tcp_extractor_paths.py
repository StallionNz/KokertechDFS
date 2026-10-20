"""Focused coverage for ADB-TCP DataExtractor branches."""

from __future__ import annotations

from pathlib import Path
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
