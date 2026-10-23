"""A failed acquisition must not look like an absent one (scan finding F-4).

One test per converted site. Each one simulates the failure the site used to
swallow and asserts the result is *not* the empty value it used to return.
"""

from __future__ import annotations

import pathlib
import sqlite3
import zipfile

import pytest

from dfs.core.acquisition import AcquisitionLog, AcquisitionStatus
from dfs.modules.apk.secrets import scan_archive_with_status
from dfs.modules.credentials import pin as pin_mod
from dfs.modules.credentials._passkey_exports import parse_passkeys_from_sqlite
from dfs.modules.crypto_wallet import wallet as wallet_mod


class _FailingDevices:
    """Device manager stub: root works, every read fails."""

    def __init__(self) -> None:
        self.pulled: list[str] = []

    def has_root(self, serial: str) -> bool:
        return True

    def pull(self, serial: str, remote: str, target: pathlib.Path, timeout_s: float = 0.0) -> None:
        self.pulled.append(remote)
        raise TimeoutError("adb pull timed out")

    def shell(self, serial: str, command: str, timeout_s: float = 0.0) -> str:
        raise RuntimeError("su: not found")


def test_lockscreen_audit_reports_an_unreadable_db_instead_of_no_lockscreen() -> None:
    audit = pin_mod.audit_lockscreen_security(_FailingDevices(), "SERIAL")

    assert audit.status is AcquisitionStatus.FAILED
    sources = {entry["source"] for entry in audit.acquisition_errors}
    assert any("locksettings.db" in source for source in sources)
    assert any(
        "probe" in entry["operation"] or "su" in entry["operation"]
        for entry in audit.acquisition_errors
    )
    # The old behaviour produced "lockscreen is disabled or unsecured" from
    # defaulted False flags. The recommendation must not read as a finding.
    assert "INCOMPLETE" in audit.recommendation


def test_lockscreen_audit_stays_ok_when_the_device_answers(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "locksettings.db"
    connection = sqlite3.connect(db)
    connection.execute("CREATE TABLE locksettings(name TEXT, value TEXT)")
    connection.execute("INSERT INTO locksettings VALUES('lockscreen.disabled', '1')")
    connection.commit()
    connection.close()

    class _Devices(_FailingDevices):
        def pull(self, serial, remote, target, timeout_s=0.0):
            pathlib.Path(target).write_bytes(db.read_bytes())

        def shell(self, serial, command, timeout_s=0.0):
            return "HAS_PWD_KEY"

    audit = pin_mod.audit_lockscreen_security(_Devices(), "SERIAL")

    assert audit.status is AcquisitionStatus.OK
    assert audit.acquisition_errors == []
    assert audit.has_legacy_key is True
    assert "INCOMPLETE" not in audit.recommendation


def test_keystore_scan_records_a_malformed_keystore_but_not_plain_text() -> None:
    log = AcquisitionLog(subject="crypto_wallet_scan")

    # A payload that is meant to be JSON but is not: a real parse failure.
    wallet_mod.detect_web3_keystores('{"crypto": {"cipher":', source="keystore.json", log=log)
    assert log.failed is True
    assert log.errors[0].source == "keystore.json"

    # Plain text is not JSON by design; the regex fallback is not a failure and
    # must not be reported as one.
    clean = AcquisitionLog(subject="crypto_wallet_scan")
    assert (
        wallet_mod.detect_web3_keystores("nothing to see here", source="notes.txt", log=clean) == []
    )
    assert clean.failed is False


def test_wallet_scan_reports_an_unreadable_file_instead_of_an_empty_result(
    tmp_path: pathlib.Path,
) -> None:
    report = wallet_mod.scan_file_for_crypto_artifacts(tmp_path)

    assert report["status"] == "failed"
    assert report["addresses"] == []
    assert report["acquisition_errors"]
    assert report["acquisition_errors"][0]["source"] == str(tmp_path)


def test_wallet_scan_reports_ok_for_a_readable_file(tmp_path: pathlib.Path) -> None:
    evidence = tmp_path / "crypto_evidence.txt"
    evidence.write_text("nothing to see here\n", encoding="utf-8")

    report = wallet_mod.scan_file_for_crypto_artifacts(evidence)

    assert report["status"] == "empty"
    assert report["acquisition_errors"] == []


def test_apk_secret_scan_reports_an_unreadable_archive_instead_of_no_findings(
    tmp_path: pathlib.Path,
) -> None:
    not_an_apk = tmp_path / "broken.apk"
    not_an_apk.write_bytes(b"this is not a zip archive")

    result = scan_archive_with_status(not_an_apk)

    assert result.status is AcquisitionStatus.FAILED
    assert result.matches == []
    assert result.acquisition_errors
    assert result.acquisition_errors[0]["operation"]


def test_apk_secret_scan_reports_empty_for_a_readable_archive(tmp_path: pathlib.Path) -> None:
    apk = tmp_path / "clean.apk"
    with zipfile.ZipFile(apk, "w") as archive:
        archive.writestr("assets/notes.txt", "no credentials here")

    result = scan_archive_with_status(apk)

    assert result.status is AcquisitionStatus.EMPTY
    assert result.matches == []
    assert result.acquisition_errors == []


def test_passkey_parse_records_a_corrupt_database(tmp_path: pathlib.Path) -> None:
    corrupt = tmp_path / "fido_credential.db"
    # Valid SQLite magic, then a page full of rubbish: the header check passes and
    # the SELECT fails, which is the case that used to be swallowed.
    corrupt.write_bytes(b"SQLite format 3\x00" + bytes(512))

    log = AcquisitionLog(subject="passkey_parse")
    records = parse_passkeys_from_sqlite(corrupt, log=log)

    assert records == []
    assert log.failed is True
    assert log.errors[0].source == str(corrupt)


def test_passkey_parse_records_nothing_for_a_readable_database(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "credentials.db"
    connection = sqlite3.connect(db)
    connection.execute("CREATE TABLE rp_ids(rp_id TEXT)")
    connection.commit()
    connection.close()

    log = AcquisitionLog(subject="passkey_parse")
    parse_passkeys_from_sqlite(db, log=log)

    assert log.failed is False


def test_passkey_artifact_requires_an_acquisition_state() -> None:
    """A new construction site must state what happened, not inherit a silent `ok`."""
    from dfs.modules.credentials.fido2 import PasskeyArtifact

    with pytest.raises(TypeError):
        PasskeyArtifact(remote_path="/data/x.db", local_path=None, size=None, records=[])


_CONVERTED = (
    "dfs/modules/credentials/pin.py",
    "dfs/modules/crypto_wallet/wallet.py",
    "dfs/modules/apk/secrets.py",
)


def test_no_unlabelled_swallow_remains_in_the_converted_modules() -> None:
    """The track's acceptance criterion, asserted instead of grepped by hand.

    A swallow that is deliberate has to say so on its own line; anything else is
    the defect this track exists to remove.
    """
    repo_root = pathlib.Path(__file__).resolve().parents[2]
    offenders: list[str] = []
    for relative in _CONVERTED:
        lines = (repo_root / relative).read_text(encoding="utf-8").splitlines()
        for index, line in enumerate(lines):
            if "except Exception" not in line:
                continue
            body = lines[index + 1].strip() if index + 1 < len(lines) else ""
            if body != "pass":
                continue
            if "#" not in line.split("except Exception", 1)[1]:
                offenders.append(f"{relative}:{index + 1}: {line.strip()}")
    assert offenders == [], offenders


def test_the_justified_best_effort_sites_still_swallow_by_design() -> None:
    """Scoping proof (R4): the one labelled site is deliberately untouched.

    The GUI authorization write used to be the second site. The 2026-10-24 audit
    converted it: its silence hid a missing audit record, which is the failure
    this module exists to make expressible.
    """
    repo_root = pathlib.Path(__file__).resolve().parents[2]
    labelled = {"dfs/core/http.py": "best-effort cache cleanup"}
    for relative, label in labelled.items():
        assert label in (repo_root / relative).read_text(encoding="utf-8"), relative

    # Converted, not swallowed: a failed write is named in the result and the log.
    module_window = (repo_root / "kokertechdfs/ui/module_window.py").read_text(encoding="utf-8")
    assert "AUTHORIZATION RECORD NOT WRITTEN" in module_window
    assert "pass  # best-effort; never block the UI" not in module_window

    # The third cited site is not a swallow at all: it raises a ClickException.
    assert "TUI unavailable" in (repo_root / "dfs_headless_cli/main.py").read_text(encoding="utf-8")
