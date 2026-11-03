"""Deterministic coverage for USB backup and content-provider paths."""

import io
import subprocess
import tarfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from dfs.modules.exploitation.usb.backup import BackupExtractor
from dfs.modules.exploitation.usb.content import ContentProviderAccess

SERIAL = "device-123"
URI = "content://settings/system"


def test_create_backup_that_writes_nothing_is_not_a_backup(tmp_path: Path) -> None:
    """``adb backup`` exits 0 when the user declines the on-device prompt.

    This path answered ``success=True, backup_file=<path>`` whenever adb exited
    0 and never looked at the path, so a file that does not exist was recorded
    as a backup created at a named location.
    """
    extractor = BackupExtractor("adb-custom")
    output = str(tmp_path / "backup.ab")

    with patch(
        "dfs.modules.exploitation.usb.backup.subprocess.run",
        return_value=MagicMock(returncode=0, stderr=""),
    ):
        missing = extractor.create_backup(SERIAL, output)

    assert missing.success is False
    assert missing.backup_file == "", "a backup that was not written has no file"
    assert "exited 0" in (missing.error or "")
    assert "wrote nothing" in (missing.error or "")

    # An empty file is the same answer: the run wrote no data.
    Path(output).write_bytes(b"")
    with patch(
        "dfs.modules.exploitation.usb.backup.subprocess.run",
        return_value=MagicMock(returncode=0, stderr=""),
    ):
        empty = extractor.create_backup(SERIAL, output)

    assert empty.success is False
    assert empty.backup_file == ""


def test_create_backup_command_options_and_failures(tmp_path: Path) -> None:
    extractor = BackupExtractor("adb-custom")
    output = str(tmp_path / "backup.ab")

    def _adb_writes(*_args: object, **_kwargs: object) -> MagicMock:
        # adb writes the backup file it was asked for.
        Path(output).write_bytes(b"ANDROID BACKUP\n1\n0\nnone\n")
        return MagicMock(returncode=0, stderr="")

    with patch(
        "dfs.modules.exploitation.usb.backup.subprocess.run",
        side_effect=_adb_writes,
    ) as run:
        result = extractor.create_backup(SERIAL, output, include_apk=False, include_shared=False)
    assert result.success is True
    assert result.backup_file == output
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
    # Four header lines: magic, version, compression, encryption.
    backup.write_bytes(b"ANDROID BACKUP\n1\n0\nnone\nPAYLOAD")

    # Decryption is not implemented. It must say so, and it must not put files
    # on disk: this path used to write four invented entries as extracted
    # evidence.
    decrypted = extractor.extract_backup(str(backup), str(tmp_path / "decrypted"), decrypt=True)
    assert decrypted.success is False
    assert "not implemented" in (decrypted.error or "")
    assert decrypted.extracted_files == []
    assert list((tmp_path / "decrypted").iterdir()) == []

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


def _write_tar(path: Path, members: dict[str, bytes]) -> None:
    with tarfile.open(path, "w") as output:
        for name, payload in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(payload)
            output.addfile(info, io.BytesIO(payload))


def test_backup_extract_tar_and_analysis(tmp_path: Path) -> None:
    extractor = BackupExtractor()
    archive = tmp_path / "backup.tar"
    _write_tar(
        archive,
        {
            "apps/one/data": b"x",
            "apps/one/base": b"x",
            "apps/two/data": b"x",
        },
    )
    files = extractor._extract_raw_backup(str(archive), str(tmp_path / "tar-out"))
    assert len(files) == 3
    assert (tmp_path / "tar-out" / "apps" / "one" / "data").read_bytes() == b"x"

    tar_analysis = extractor.analyze_backup(str(archive))
    assert tar_analysis["compression"] == "tar"
    assert tar_analysis["app_count"] == 2
    assert tar_analysis["is_encrypted"] is None

    ab = tmp_path / "plain.ab"
    ab.write_bytes(b"ANDROID BACKUP\n2\n1\nnone\n" + b"\x00" * 8 + b"PKpayload")
    analysis = extractor.analyze_backup(str(ab))
    assert analysis["version"] == "2"
    assert analysis["is_encrypted"] is False
    assert analysis["compression"] == "deflate"
    # Counting apps in an AB file needs extraction, so it is not 0.
    assert analysis["app_count"] is None
    assert analysis["app_count_note"] == "requires extraction"

    encrypted = tmp_path / "encrypted.ab"
    encrypted.write_bytes(b"ANDROID BACKUP\n5\n1\nAES-256\n" + b"\x00" * 8)
    assert extractor.analyze_backup(str(encrypted))["is_encrypted"] is True

    short = tmp_path / "short.ab"
    short.write_bytes(b"ANDROID BACKUP\n2\n")
    # A header that stops before the encryption line cannot say, so it must not
    # answer either way.
    assert extractor.analyze_backup(str(short))["is_encrypted"] is None


def test_raw_ab_extraction_skips_the_whole_variable_length_header(tmp_path: Path) -> None:
    """The header ends at the fourth newline, whatever length that is.

    A fixed 24-byte skip is correct only when the encryption line is ``none``;
    with a two-digit version the header is 25 bytes, so the old offset started
    the ".bin" one byte into the payload.
    """
    extractor = BackupExtractor()
    payload = b"PK\x03\x04 a tar payload"
    ab = tmp_path / "backup.ab"
    ab.write_bytes(b"ANDROID BACKUP\n10\n0\nnone\n" + payload)
    out = tmp_path / "out"
    out.mkdir()

    files = extractor._extract_raw_backup(str(ab), str(out))

    assert len(files) == 1
    assert Path(files[0]).read_bytes() == payload


def test_raw_ab_extraction_refuses_an_encrypted_payload(tmp_path: Path) -> None:
    """Ciphertext is not a tar payload, and must not be written as one."""
    extractor = BackupExtractor()
    ab = tmp_path / "encrypted.ab"
    ab.write_bytes(b"ANDROID BACKUP\n5\n1\nAES-256\n" + b"\x00" * 16)

    result = extractor.extract_backup(str(ab), str(tmp_path / "out"), decrypt=False)

    assert result.success is False
    assert "ciphertext" in (result.error or "")
    assert list((tmp_path / "out").iterdir()) == []


def test_raw_ab_extraction_names_a_truncated_header(tmp_path: Path) -> None:
    """A header that stops early says so instead of copying what follows."""
    extractor = BackupExtractor()
    ab = tmp_path / "short.ab"
    ab.write_bytes(b"ANDROID BACKUP\n2\n")

    result = extractor.extract_backup(str(ab), str(tmp_path / "out"), decrypt=False)

    assert result.success is False
    assert "header ended after" in (result.error or "")
    assert list((tmp_path / "out").iterdir()) == []


def test_tar_extraction_refuses_a_member_over_the_byte_ceiling(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A crafted backup archive is extracted within a bound, not until the disk fills."""
    from dfs.modules.exploitation.usb import backup as backup_module

    monkeypatch.setattr(backup_module, "MAX_BACKUP_ENTRY_BYTES", 16)
    archive = tmp_path / "big.tar"
    _write_tar(archive, {"apps/big/data": b"x" * 100})

    with pytest.raises(ValueError, match="ceiling"):
        BackupExtractor()._extract_raw_backup(str(archive), str(tmp_path / "out"))

    assert not (tmp_path / "out" / "apps" / "big" / "data").exists()


def test_tar_extraction_refuses_more_members_than_the_ceiling(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Empty members cost no bytes, so the byte budgets cannot stop an inode flood.

    The tar branch streams through ``copy_entry_bounded`` for size but kept no
    member count, so a backup of millions of empty files passed every check and
    the run wrote until the volume ran out of inodes.
    """
    from dfs.modules.exploitation.usb import backup as backup_module

    monkeypatch.setattr(backup_module, "MAX_BACKUP_ENTRIES", 3)
    archive = tmp_path / "flood.tar"
    _write_tar(archive, {f"apps/e{index}": b"" for index in range(5)})
    out = tmp_path / "out"

    with pytest.raises(ValueError, match="member ceiling"):
        BackupExtractor()._extract_raw_backup(str(archive), str(out))

    assert not (out / "apps" / "e4").exists()


def test_tar_extraction_at_the_member_ceiling_still_extracts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from dfs.modules.exploitation.usb import backup as backup_module

    monkeypatch.setattr(backup_module, "MAX_BACKUP_ENTRIES", 3)
    archive = tmp_path / "at-cap.tar"
    _write_tar(archive, {f"apps/e{index}": b"x" for index in range(3)})

    files = BackupExtractor()._extract_raw_backup(str(archive), str(tmp_path / "out"))

    assert len(files) == 3


def test_an_explicit_member_ceiling_lets_a_larger_backup_through(tmp_path: Path) -> None:
    """A genuine backup over the built-in ceiling can pass its own.

    The ceiling exists to stop a crafted archive of empty members from
    exhausting the volume's inodes. A real ``/data`` backup can legitimately be
    bigger, and refusing it whole left the operator with no evidence and no way
    to say "this one is fine".
    """
    archive = tmp_path / "large.tar"
    _write_tar(archive, {f"apps/e{index}": b"x" for index in range(5)})
    extractor = BackupExtractor()

    refused = extractor.extract_backup(
        str(archive), str(tmp_path / "refused"), decrypt=False, max_entries=4
    )
    assert refused.success is False
    assert "4-member ceiling" in (refused.error or ""), refused.error
    # The refusal happens at the ceiling, so the members before it are already
    # written — the same shape as the zip extractor. What must never appear is
    # the member past the ceiling.
    assert sorted(path.name for path in (tmp_path / "refused" / "apps").iterdir()) == [
        "e0",
        "e1",
        "e2",
        "e3",
    ]

    allowed = extractor.extract_backup(
        str(archive), str(tmp_path / "allowed"), decrypt=False, max_entries=5
    )
    assert allowed.success is True, allowed.error
    assert len(allowed.extracted_files) == 5


def test_the_default_member_ceiling_is_still_the_built_in_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Passing no ceiling must not mean "no ceiling"."""
    from dfs.modules.exploitation.usb import backup as backup_module

    monkeypatch.setattr(backup_module, "MAX_BACKUP_ENTRIES", 2)
    archive = tmp_path / "default.tar"
    _write_tar(archive, {f"apps/e{index}": b"x" for index in range(3)})

    result = BackupExtractor().extract_backup(str(archive), str(tmp_path / "out"), decrypt=False)

    assert result.success is False
    assert "2-member ceiling" in (result.error or ""), result.error


def test_raw_ab_payload_is_copied_within_the_byte_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The ``.ab`` branch carries the payload, so it obeys the same ceiling.

    The ``.tar`` branch streams through ``copy_entry_bounded`` while ``.ab`` used
    ``shutil.copyfileobj``, so a payload over the ceiling was copied whole and
    filled the volume the case lives on instead of failing as an overrun.
    """
    from dfs.modules.exploitation.usb import backup as backup_module

    monkeypatch.setattr(backup_module, "MAX_BACKUP_ENTRY_BYTES", 1024)
    monkeypatch.setattr(backup_module, "MAX_BACKUP_TOTAL_BYTES", 1024)
    ab = tmp_path / "big.ab"
    ab.write_bytes(b"ANDROID BACKUP\n5\n0\nnone\n" + b"x" * (2 * 1024 * 1024))
    out = tmp_path / "out"

    result = BackupExtractor().extract_backup(str(ab), str(out), decrypt=False)

    assert result.success is False
    assert "ceiling" in (result.error or ""), result.error
    # A refused copy must not leave a truncated payload that reads as evidence.
    assert not (out / "raw_backup_data.bin").exists()


def test_backup_extract_tar_refuses_a_member_that_escapes(tmp_path: Path) -> None:
    extractor = BackupExtractor()
    archive = tmp_path / "evil.tar"
    _write_tar(archive, {"../escape": b"x"})

    result = extractor.extract_backup(str(archive), str(tmp_path / "out"), decrypt=False)

    assert result.success is False
    assert "Unsafe archive member" in (result.error or "")
    assert not (tmp_path / "escape").exists()


def test_list_backups_does_not_claim_archives_from_the_system_temp_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A backup in the OS temp dir belongs to nobody, so it is not listed."""
    import tempfile

    sys_temp = tmp_path / "sys-temp"
    sys_temp.mkdir()
    (sys_temp / "other-case.ab").write_bytes(b"ANDROID BACKUP\n5\n1\nnone\nPAYLOAD")
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(sys_temp))
    monkeypatch.chdir(tmp_path)

    assert BackupExtractor().list_backups("DEVICE123") == []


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
