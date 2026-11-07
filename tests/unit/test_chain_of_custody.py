import hashlib
import pathlib
import types

import pytest

from dfs.modules.reporting.chain_of_custody import (
    EvidenceItem,
    build_chain_of_custody_payload,
    generate_chain_of_custody,
    verify_chain_of_custody,
)


def test_chain_of_custody_autohash(tmp_path: pathlib.Path) -> None:
    p = tmp_path / "evidence.bin"
    p.write_bytes(b"abc")
    expected = hashlib.sha256(b"abc").hexdigest()
    text = generate_chain_of_custody(
        case_id="C1", examiner="E", notes=None, evidence=[EvidenceItem(name="x", path=str(p))]
    )
    assert expected in text


def test_chain_of_custody_renders_case_metadata_fields() -> None:
    text = generate_chain_of_custody(
        case_id="C2",
        examiner="Examiner",
        notes="Ready",
        evidence=[
            EvidenceItem(
                name="artifact-1",
                path="/tmp/evidence.json",
                sha256="abc123",
                category="extract-sms",
                source_command="extract sms",
                device_serial="SER-1",
                collected_at_utc="2026-03-09T00:00:00Z",
                size_bytes=42,
                integrity_status="verified",
            )
        ],
    )

    assert "Category: extract-sms" in text
    assert "Source command: extract sms" in text
    assert "Integrity status: verified" in text


def test_sign_report_file_success(monkeypatch, tmp_path: pathlib.Path) -> None:
    from dfs.modules.reporting import chain_of_custody as custody

    report = tmp_path / "report.txt"
    report.write_text("report", encoding="utf-8")
    monkeypatch.setattr(custody.shutil, "which", lambda _name: "gpg")
    calls: list[tuple[list[str], float]] = []

    def fake_run(command: list[str], *, timeout_s: float):
        calls.append((command, timeout_s))
        return types.SimpleNamespace(return_code=0, stdout="", stderr="")

    monkeypatch.setattr(custody, "run_process", fake_run)
    result = custody.sign_report_file(report, key_id="key", armor=False)

    assert result["status"] == "signed"
    assert calls[0][0] == [
        "gpg",
        "--batch",
        "--yes",
        "--detach-sign",
        "--local-user",
        "key",
        "--output",
        str(report.with_suffix(".txt.sig")),
        str(report),
    ]
    assert calls[0][1] == 60.0


def test_sign_report_file_failure_and_unavailable(monkeypatch, tmp_path: pathlib.Path) -> None:
    from dfs.modules.reporting import chain_of_custody as custody

    report = tmp_path / "report.txt"
    monkeypatch.setattr(custody.shutil, "which", lambda _name: "gpg")
    monkeypatch.setattr(
        custody,
        "run_process",
        lambda *_args, **_kwargs: types.SimpleNamespace(return_code=1, stdout="", stderr="failed"),
    )
    assert custody.sign_report_file(report)["status"] == "error"
    monkeypatch.setattr(custody.shutil, "which", lambda _name: None)
    assert custody.sign_report_file(report)["status"] == "unavailable"


def test_a_missing_evidence_file_is_named_not_sealed(tmp_path: pathlib.Path) -> None:
    """A recorded hash whose bytes are gone must not read as a checked entry."""
    gone = tmp_path / "vanished.json"  # never written
    evidence = [EvidenceItem(name="sms", path=str(gone), sha256="d" * 64)]

    payload = build_chain_of_custody_payload(
        case_id="C4", examiner="Examiner", notes=None, evidence=evidence
    )

    entry = payload["entries"][0]
    assert entry["integrity_status"] == "missing"
    # The acquisition hash stays: it records what was collected, now labelled.
    assert entry["sha256"] == "d" * 64
    assert payload["verification"]["missing_count"] == 1
    assert payload["verification"]["missing_entries"] == ["sms"]

    text = generate_chain_of_custody(
        case_id="C4", examiner="Examiner", notes=None, evidence=evidence
    )
    assert "Integrity status: missing" in text
    assert "Missing evidence files: 1 (sms)" in text


def test_a_present_file_keeps_the_status_the_inventory_gave_it(tmp_path: pathlib.Path) -> None:
    """An entry the inventory already classified is not relabelled from the path alone."""
    present = tmp_path / "evidence.bin"
    present.write_bytes(b"bytes")

    payload = build_chain_of_custody_payload(
        case_id="C5",
        examiner="Examiner",
        notes=None,
        evidence=[EvidenceItem(name="x", path=str(present), integrity_status="modified")],
    )

    assert payload["entries"][0]["integrity_status"] == "modified"
    assert payload["verification"]["missing_count"] == 0


def test_chain_of_custody_builds_hash_chain_payload() -> None:
    payload = build_chain_of_custody_payload(
        case_id="C3",
        examiner="Examiner",
        notes=None,
        evidence=[
            EvidenceItem(name="a", path="/tmp/a", sha256="1" * 64),
            EvidenceItem(name="b", path="/tmp/b", sha256="2" * 64),
        ],
    )

    assert payload["entry_count"] == 2
    assert payload["entries"][1]["previous_hash"] == payload["entries"][0]["entry_hash"]
    assert verify_chain_of_custody(payload["entries"])["status"] == "verified"
