"""The certification export a 902(14) tender needs.

A certification is a statement about specific bytes: it names the examiner, the
tool and version that read them, the UTC window the evidence was collected in,
and one SHA-256 per artifact — recorded and re-read at export time. Signing it is
only meaningful if the signature covers exactly the bytes an examiner keeps, so
the file is canonical JSON and its own digest is computed over the body.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import pathlib

from click.testing import CliRunner

import dfs
from dfs.core.case import create_case_workspace, load_case_manifest, register_case_artifact
from dfs.modules.reporting.chain_of_custody import (
    generate_examiner_keypair,
    verify_report_signature,
)
from dfs_headless_cli.report import report

CANONICAL = {"sort_keys": True, "separators": (",", ":"), "ensure_ascii": False}


def _canonical_bytes(value: object) -> bytes:
    return json.dumps(value, **CANONICAL).encode("utf-8")


def _seed_case(tmp_path: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    case_dir = tmp_path / "case"
    create_case_workspace(
        case_dir=case_dir, case_id="CASE-902", examiner="A. Examiner", title="Certification"
    )
    evidence_path = case_dir / "evidence" / "sms.json"
    evidence_path.write_text("[]", encoding="utf-8")
    register_case_artifact(
        case_dir=case_dir,
        path=evidence_path,
        category="extract-sms",
        source_command="extract sms",
        device_serial="SER-1",
    )
    return case_dir, evidence_path


def _certification(case_dir: pathlib.Path) -> dict[str, object]:
    path = case_dir / "reports" / "certification_CASE-902.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_certification_names_the_examiner_tool_window_and_each_artifact(
    tmp_path: pathlib.Path,
) -> None:
    runner = CliRunner()
    case_dir, evidence_path = _seed_case(tmp_path)

    result = runner.invoke(report, ["certify", "--case-dir", str(case_dir)])

    assert result.exit_code == 0, result.output
    payload = _certification(case_dir)
    assert payload["certification"]["kind"] == "dfs-certification"
    assert payload["case"]["case_id"] == "CASE-902"
    assert payload["examiner"] == "A. Examiner"
    assert payload["tool"]["name"] == "KokertechDFS"
    assert payload["tool"]["version"] == dfs.__version__

    window = payload["window"]
    assert window["timezone"] == "UTC"
    starts = dt.datetime.fromisoformat(str(window["start_utc"]))
    ends = dt.datetime.fromisoformat(str(window["end_utc"]))
    assert starts.tzinfo is not None and starts.utcoffset() == dt.timedelta(0)
    assert starts <= ends

    digest, _size = (
        hashlib.sha256(evidence_path.read_bytes()).hexdigest(),
        evidence_path.stat().st_size,
    )
    (artifact,) = payload["artifacts"]
    assert artifact["artifact_id"] == "artifact-0001"
    assert artifact["recorded_sha256"] == digest
    assert artifact["current_sha256"] == digest
    assert artifact["status"] == "verified"
    assert artifact["device_serial"] == "SER-1"
    assert payload["verdict"]["case_record_status"] == "verified"
    assert payload["verdict"]["artifact_status_counts"] == {"verified": 1}

    manifest = load_case_manifest(case_dir)
    assert manifest.artifacts[-1].category == "certification"


def test_the_document_is_canonical_json_with_a_digest_over_its_body(
    tmp_path: pathlib.Path,
) -> None:
    """What is signed is what is kept: the file text is the canonical body."""
    runner = CliRunner()
    case_dir, _evidence = _seed_case(tmp_path)

    result = runner.invoke(report, ["certify", "--case-dir", str(case_dir)])

    assert result.exit_code == 0, result.output
    path = case_dir / "reports" / "certification_CASE-902.json"
    text = path.read_text(encoding="utf-8")
    payload = json.loads(text)
    assert text == json.dumps(payload, **CANONICAL)

    body = {key: value for key, value in payload.items() if key != "digest"}
    assert payload["digest"]["algorithm"] == "SHA-256"
    assert payload["digest"]["value"] == hashlib.sha256(_canonical_bytes(body)).hexdigest()


def test_a_certification_can_be_signed_and_the_signature_verifies(
    tmp_path: pathlib.Path,
) -> None:
    runner = CliRunner()
    case_dir, _evidence = _seed_case(tmp_path)
    private_key, public_key = generate_examiner_keypair(tmp_path / "keys", key_name="unit")

    result = runner.invoke(
        report,
        [
            "certify",
            "--case-dir",
            str(case_dir),
            "--sign",
            "--private-key",
            str(private_key),
        ],
    )

    assert result.exit_code == 0, result.output
    path = case_dir / "reports" / "certification_CASE-902.json"
    # An RSA key writes raw PSS, so the suffix reports the format it wrote;
    # only gpg's armoured branch writes `.asc`.
    signature = pathlib.Path(str(path) + ".sig")
    assert signature.exists()
    verdict = verify_report_signature(path, signature, public_key_path=public_key)
    assert verdict["status"] == "verified"

    # The signature is detached: signing must not change the certified bytes.
    text = path.read_text(encoding="utf-8")
    payload = json.loads(text)
    body = {key: value for key, value in payload.items() if key != "digest"}
    assert payload["digest"]["value"] == hashlib.sha256(_canonical_bytes(body)).hexdigest()

    categories = [artifact.category for artifact in load_case_manifest(case_dir).artifacts]
    assert "certification-signature" in categories


def test_modified_evidence_is_certified_as_modified_and_exits_two(
    tmp_path: pathlib.Path,
) -> None:
    """A certification over drifted evidence must not read as a clean one."""
    runner = CliRunner()
    case_dir, evidence_path = _seed_case(tmp_path)
    evidence_path.write_text('[{"body": "tampered"}]', encoding="utf-8")

    result = runner.invoke(report, ["certify", "--case-dir", str(case_dir)])

    assert result.exit_code == 2
    payload = _certification(case_dir)
    (artifact,) = payload["artifacts"]
    assert artifact["status"] == "modified"
    assert artifact["recorded_sha256"] != artifact["current_sha256"]
    assert payload["verdict"]["case_record_status"] == "invalid"
    assert "modified" in str(payload["verdict"]["advisory"]).lower()


def test_an_explicit_window_is_recorded_and_an_inverted_one_is_refused(
    tmp_path: pathlib.Path,
) -> None:
    runner = CliRunner()
    case_dir, _evidence = _seed_case(tmp_path)

    result = runner.invoke(
        report,
        [
            "certify",
            "--case-dir",
            str(case_dir),
            "--window-start",
            "2026-10-01T00:00:00+00:00",
            "--window-end",
            "2026-10-02T00:00:00Z",
        ],
    )

    assert result.exit_code == 0, result.output
    window = _certification(case_dir)["window"]
    assert window["start_utc"] == "2026-10-01T00:00:00+00:00"
    assert window["end_utc"] == "2026-10-02T00:00:00+00:00"
    assert window["source"] == "examiner"

    inverted = runner.invoke(
        report,
        [
            "certify",
            "--case-dir",
            str(case_dir),
            "--window-start",
            "2026-10-03T00:00:00+00:00",
            "--window-end",
            "2026-10-02T00:00:00+00:00",
            "--output",
            str(tmp_path / "inverted.json"),
        ],
    )
    assert inverted.exit_code == 2
    assert "window-start" in inverted.output + inverted.stderr
    assert not (tmp_path / "inverted.json").exists()


def test_text_format_carries_the_statement_and_every_hash(tmp_path: pathlib.Path) -> None:
    runner = CliRunner()
    case_dir, evidence_path = _seed_case(tmp_path)

    result = runner.invoke(report, ["certify", "--case-dir", str(case_dir), "--format", "text"])

    assert result.exit_code == 0, result.output
    text = (case_dir / "reports" / "certification_CASE-902.txt").read_text(encoding="utf-8")
    digest = hashlib.sha256(evidence_path.read_bytes()).hexdigest()
    assert "FRE 902(14)" in text
    assert "A. Examiner" in text
    assert f"KokertechDFS v{dfs.__version__}" in text
    assert digest in text
    assert "UTC" in text
