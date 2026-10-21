"""The case store's hash-chained audit trail is checked, not just written.

Each `events` row carries the previous row's SHA-256, so a deleted or edited row
is detectable — but only if something recomputes the chain. The integrity report
used to call the artifact hashes and never the chain, so a case with a rewritten
history still reported "verified".
"""

from __future__ import annotations

import json
import pathlib
import sqlite3
import zipfile
from contextlib import closing

import pytest

from dfs.core._case_reporting import case_integrity_report, export_case_bundle
from dfs.core._case_store import STORE_FILENAME, CaseStore, verify_event_chain
from dfs.core.case import create_case_workspace, register_case_artifact


def _case(tmp_path: pathlib.Path) -> pathlib.Path:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-CHAIN", examiner="Examiner", title="Chain"
    )
    artifact = case_dir / "evidence" / "capture.bin"
    artifact.write_bytes(b"evidence")
    register_case_artifact(
        case_dir=case_dir, path=artifact, category="forensics-dump", source_command="demo"
    )
    return case_dir


def _execute(case_dir: pathlib.Path, sql: str) -> None:
    with closing(sqlite3.connect(case_dir / STORE_FILENAME)) as conn, conn:
        conn.execute(sql)


def test_a_fresh_event_chain_verifies(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)

    result = verify_event_chain(CaseStore.open(case_dir).event_chain())

    assert result["status"] == "verified"
    assert result["event_count"] >= 1
    assert result["chain_head_sha256"]


def test_a_deleted_event_invalidates_the_integrity_verdict(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)
    assert case_integrity_report(case_dir)["summary"]["custody_chain_status"] == "verified"

    _execute(case_dir, "DELETE FROM events WHERE event_id = (SELECT MIN(event_id) FROM events)")

    report = case_integrity_report(case_dir)
    assert report["summary"]["event_chain_status"] == "invalid"
    # A broken audit trail invalidates the *record*, not the evidence verdict:
    # the artifact bytes are untouched, and conflating the two would accuse the
    # examiner of tampering with evidence they did not touch (R1/R2).
    assert report["summary"]["custody_chain_status"] == "verified"
    assert report["summary"]["case_record_status"] == "invalid"
    assert report["case_record_status"] == "invalid"
    assert "audit trail" in report["advisory"]


def test_an_empty_inventory_is_not_verified(tmp_path: pathlib.Path) -> None:
    """A case with nothing registered has nothing verified.

    The verdict fell through to ``verified`` whenever no artifact was modified,
    missing or unreadable — including when there were no artifacts at all, so the
    one word a reader scans was asserted over zero evidence (scan F-9).
    """
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-EMPTY", examiner="Examiner", title="Empty"
    )

    report = case_integrity_report(case_dir)

    assert report["summary"]["artifact_count"] == 0
    assert report["summary"]["custody_chain_status"] == "empty"
    assert report["summary"]["case_record_status"] == "empty"
    assert "nothing to verify" in report["advisory"]


def test_an_edited_event_invalidates_the_chain(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)

    _execute(
        case_dir,
        "UPDATE events SET actor = 'someone-else' WHERE event_id = (SELECT MIN(event_id) FROM events)",
    )

    assert case_integrity_report(case_dir)["summary"]["event_chain_status"] == "invalid"


def test_an_empty_event_chain_is_not_verified() -> None:
    """No events is an absence, not an intact chain.

    ``verify_event_chain`` returned ``verified`` for an empty list, so a case
    whose audit trail was gone still produced a passing record verdict (D-1).
    """
    assert verify_event_chain([])["status"] != "verified"


def test_a_deleted_store_is_not_verified_and_is_not_recreated(tmp_path: pathlib.Path) -> None:
    """Deleting the audit trail must not be repaired by the verdict that reads it.

    ``case_integrity_report`` used ``CaseStore.open``, which creates the store
    and migrates the manifest into it — so the report made the evidence it then
    verified, and a deleted trail read as verified with one migrated event (D-1).
    """
    case_dir = _case(tmp_path)
    store = case_dir / STORE_FILENAME
    for suffix in ("", "-wal", "-shm"):
        pathlib.Path(str(store) + suffix).unlink(missing_ok=True)

    report = case_integrity_report(case_dir)

    assert report["summary"]["event_chain_status"] == "unavailable"
    assert report["summary"]["case_record_status"] == "unverified"
    assert report["advisory"].startswith("The case audit trail is unavailable")
    assert not store.exists(), "verification must not create the store it checks"


def test_a_corrupt_store_reports_invalid_instead_of_raising(tmp_path: pathlib.Path) -> None:
    """An unreadable audit trail is a verdict, not a traceback (D-2)."""
    case_dir = _case(tmp_path)
    (case_dir / STORE_FILENAME).write_bytes(b"this is not a sqlite database")

    report = case_integrity_report(case_dir)

    assert report["summary"]["event_chain_status"] == "invalid"
    assert report["summary"]["case_record_status"] == "invalid"
    assert "audit trail" in report["advisory"]


def test_a_locked_store_is_unavailable_rather_than_tampered(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ "Cannot verify right now" is not the same verdict as "the chain is broken".

    A store that is locked or unreadable may still be intact, so it feeds the
    unavailable path (record unverified) and never accuses the examiner of
    tampering with a trail nobody has read yet.
    """
    import sqlite3

    from dfs.core import _case_store

    case_dir = _case(tmp_path)

    def locked(cls: type, path: pathlib.Path) -> list[object]:
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(_case_store.CaseStore, "read_events", classmethod(locked))

    report = case_integrity_report(case_dir)

    assert report["summary"]["event_chain_status"] == "unavailable"
    assert report["summary"]["case_record_status"] == "unverified"
    assert "cannot be verified" in report["advisory"]


def test_a_corrupt_store_still_lets_the_bundle_be_exported(tmp_path: pathlib.Path) -> None:
    """The bundle is how a damaged case leaves the machine; it may not abort."""
    case_dir = _case(tmp_path)
    (case_dir / STORE_FILENAME).write_bytes(b"this is not a sqlite database")

    payload = export_case_bundle(case_dir=case_dir, output_path=tmp_path / "bundle.zip")

    assert payload["event_chain_status"] == "invalid"
    assert payload["event_chain_entry_count"] == 0
    assert (tmp_path / "bundle.zip").is_file()


def test_an_exported_bundle_carries_the_verified_event_chain(tmp_path: pathlib.Path) -> None:
    case_dir = _case(tmp_path)

    payload = export_case_bundle(case_dir=case_dir, output_path=tmp_path / "bundle.zip")

    assert payload["event_chain_status"] == "verified"
    assert payload["event_chain_entry_count"] >= 1
    with zipfile.ZipFile(tmp_path / "bundle.zip") as archive:
        events = json.loads(archive.read(f"{payload['case_id']}/bundle/events.json"))
    assert events["verification"]["status"] == "verified"
    assert events["events"]
