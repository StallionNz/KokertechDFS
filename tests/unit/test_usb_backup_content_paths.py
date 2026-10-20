"""Deterministic coverage for USB backup and content-provider paths."""

import subprocess
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

from dfs.modules.exploitation.usb.backup import BackupExtractor
from dfs.modules.exploitation.usb.content import ContentProviderAccess

SERIAL = "device-123"
URI = "content://settings/system"


def test_create_backup_command_options_and_failures(tmp_path: Path) -> None:
    extractor = BackupExtractor("adb-custom")
    output = str(tmp_path / "backup.ab")
    with patch(
        "dfs.modules.exploitation.usb.backup.subprocess.run",
        return_value=MagicMock(returncode=0, stderr=""),
    ) as run:
        result = extractor.create_backup(SERIAL, output, include_apk=False, include_shared=False)
    assert result.success is True
    assert run.call_args.args[0] == ["adb-custom", "-s", SERIAL, "backup", "-all", "-f", output]

    with patch(
        "dfs.modules.exploitation.usb.backup.subprocess.run",
        return_value=MagicMock(returncode=1, stderr="denied"),
    ):
        assert extractor.create_backup(SERIAL, output).error == "denied"
    with patch(
        "dfs.modules.exploitation.usb.backup.subprocess.run",
        side_effect=subprocess.TimeoutExpired("adb", 1),
    ):
        assert extractor.create_backup(SERIAL, output).error == "Backup creation timeout"
    with patch(
        "dfs.modules.exploitation.usb.backup.subprocess.run",
        side_effect=FileNotFoundError(),
    ):
        assert "adb not found" in extractor.create_backup(SERIAL, output).error


def test_backup_extract_decrypt_raw_and_invalid(tmp_path: Path) -> None:
    extractor = BackupExtractor()
    backup = tmp_path / "backup.ab"
    backup.write_bytes(b"ANDROID BACKUP\n1\n\n\n\n\n\n\n\nPAYLOAD")
    decrypted = extractor.extract_backup(str(backup), str(tmp_path / "decrypted"), decrypt=True)
    assert decrypted.success is True
    assert len(decrypted.extracted_files) == 4

    raw_dir = tmp_path / "raw"
    raw = extractor.extract_backup(str(backup), str(raw_dir), decrypt=False)
    assert raw.success is True
    assert (raw_dir / "raw_backup_data.bin").read_bytes() == b"PAYLOAD"

    invalid = tmp_path / "invalid.ab"
    invalid.write_bytes(b"bad")
    assert extractor.extract_backup(str(invalid), str(tmp_path / "out")).success is False
    assert (
        extractor.extract_backup(str(tmp_path / "wrong.txt"), str(tmp_path / "out")).success
        is False
    )


def test_backup_extract_tar_and_analysis(tmp_path: Path) -> None:
    extractor = BackupExtractor()
    archive = tmp_path / "backup.tar"
    with zipfile.ZipFile(archive, "w") as output:
        output.writestr("apps/one/data", "x")
        output.writestr("apps/one/base", "x")
        output.writestr("apps/two/data", "x")
    files = extractor._extract_raw_backup(str(archive), str(tmp_path / "tar-out"))
    assert len(files) == 3

    ab = tmp_path / "plain.ab"
    ab.write_bytes(b"ANDROID BACKUP\n2\n\n\n\n\n\n\n\nPKpayload")
    analysis = extractor.analyze_backup(str(ab))
    assert analysis["version"] == "2"
    assert analysis["is_encrypted"] is False
    assert analysis["compression"] == "tar"


def test_content_query_commands_and_parsing() -> None:
    access = ContentProviderAccess("adb-custom")
    response = MagicMock(
        returncode=0, stdout="_id\tname\n1\tAlice\ninvalid\trow\textra\n", stderr=""
    )
    with patch("dfs.modules.exploitation.usb.content.subprocess.run", return_value=response) as run:
        result = access.query(
            SERIAL,
            URI,
            projection=["_id", "name"],
            selection="_id = ?",
            selection_args=["1"],
            sort_order="name ASC",
        )
    assert result.success is True
    assert result.data == [{"_id": "1", "name": "Alice"}]
    command = run.call_args.args[0]
    assert (
        "--projection" in command
        and "--where" in command
        and "--args" in command
        and "--sort" in command
    )


def test_content_query_failures_insert_delete_and_providers() -> None:
    access = ContentProviderAccess()
    with patch(
        "dfs.modules.exploitation.usb.content.subprocess.run",
        return_value=MagicMock(returncode=1, stderr="denied", stdout=""),
    ):
        assert access.query(SERIAL, URI).error == "denied"
        assert access.insert(SERIAL, URI, {"name": "x"}).error == "denied"
        assert access.delete(SERIAL, URI, "name = ?", ["x"]).error == "denied"
    with patch(
        "dfs.modules.exploitation.usb.content.subprocess.run",
        side_effect=subprocess.TimeoutExpired("adb", 1),
    ):
        assert access.query(SERIAL, URI).error == "Query timeout"
    with patch(
        "dfs.modules.exploitation.usb.content.subprocess.run",
        side_effect=FileNotFoundError(),
    ):
        assert "adb not found" in access.query(SERIAL, URI).error
        assert access.list_providers(SERIAL) == []

    successful = MagicMock(returncode=0, stdout="42", stderr="")
    with patch("dfs.modules.exploitation.usb.content.subprocess.run", return_value=successful):
        assert access.insert(SERIAL, URI, {"name": "x"}).data[0]["inserted_id"] == "42"
        assert access.delete(SERIAL, URI, "name = ?", ["x"]).data[0]["deleted_count"] == "42"
        assert len(access.list_providers(SERIAL)) == 5


def test_content_dry_run_convenience_methods() -> None:
    access = ContentProviderAccess()
    for operation in (
        access.get_contacts,
        access.get_call_log,
        access.get_sms,
        access.get_calendar_events,
        access.get_settings,
    ):
        assert operation(SERIAL, dry_run=True).success is True
    assert access.insert(SERIAL, URI, {}, dry_run=True).success is True
    assert access.delete(SERIAL, URI, "x", dry_run=True).success is True
    assert len(access.list_providers(SERIAL, dry_run=True)) == 5
