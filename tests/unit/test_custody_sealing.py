from __future__ import annotations

import base64
import json
import pathlib

import pytest

from dfs.core.custody import (
    seal_artifact,
    verify_artifact_seal,
)
from dfs.core.exceptions import CustodyConfigError, CustodyTamperError


def test_custody_sealing_roundtrip(tmp_path: pathlib.Path) -> None:
    # 1. Create a dummy artifact file
    artifact = tmp_path / "evidence.txt"
    artifact.write_text("Confidential Forensic Evidence Content", encoding="utf-8")

    # 2. Seal the artifact
    signing_key = b"very-secure-signing-key-123456789"
    sig_path = seal_artifact(
        serial="device123",
        remote_path="/data/data/com.app/files/evidence.txt",
        local_path=artifact,
        signing_key=signing_key,
    )

    assert sig_path.exists()
    assert sig_path.name == "evidence.txt.metadata.json.sig"

    # Check contents
    sig_content = json.loads(sig_path.read_text(encoding="utf-8"))
    assert sig_content["seal_version"] == "DFS-CUSTODY-SEAL-1"
    assert "metadata" in sig_content
    assert sig_content["metadata"]["seal_version"] == "DFS-CUSTODY-SEAL-1"
    assert sig_content["algorithms"]["metadata_signature"] == "HMAC-SHA256"
    assert "hmac_sha256" in sig_content
    assert "aes256gcm_envelope" in sig_content

    # 3. Verify the seal
    res = verify_artifact_seal(sig_path, signing_key=signing_key)
    assert res["status"] == "verified"
    assert res["metadata"]["serial"] == "device123"
    assert res["metadata"]["remote_path"] == "/data/data/com.app/files/evidence.txt"


def test_custody_sealing_tamper_file(tmp_path: pathlib.Path) -> None:
    artifact = tmp_path / "evidence.txt"
    artifact.write_text("Confidential Forensic Evidence Content", encoding="utf-8")

    signing_key = b"very-secure-signing-key-123456789"
    sig_path = seal_artifact(
        serial="device123",
        remote_path="/data/data/com.app/files/evidence.txt",
        local_path=artifact,
        signing_key=signing_key,
    )

    # Tamper with the artifact content
    artifact.write_text("Confidential Forensic Evidence Content - TAMPERED", encoding="utf-8")

    with pytest.raises(CustodyTamperError) as exc_info:
        verify_artifact_seal(sig_path, signing_key=signing_key)
    assert "content tampered" in str(exc_info.value).lower()


def test_custody_sealing_tamper_signature_fields(tmp_path: pathlib.Path) -> None:
    artifact = tmp_path / "evidence.txt"
    artifact.write_text("Confidential Forensic Evidence Content", encoding="utf-8")

    signing_key = b"very-secure-signing-key-123456789"
    sig_path = seal_artifact(
        serial="device123",
        remote_path="/data/data/com.app/files/evidence.txt",
        local_path=artifact,
        signing_key=signing_key,
    )

    # Tamper with the HMAC signature in the signature file
    sig_content = json.loads(sig_path.read_text(encoding="utf-8"))
    sig_content["hmac_sha256"] = "f" * 64
    sig_path.write_text(json.dumps(sig_content), encoding="utf-8")

    with pytest.raises(CustodyTamperError) as exc_info:
        verify_artifact_seal(sig_path, signing_key=signing_key)
    assert "signature validation failed" in str(exc_info.value).lower()


def test_custody_sealing_tamper_envelope(tmp_path: pathlib.Path) -> None:
    artifact = tmp_path / "evidence.txt"
    artifact.write_text("Confidential Forensic Evidence Content", encoding="utf-8")

    signing_key = b"very-secure-signing-key-123456789"
    sig_path = seal_artifact(
        serial="device123",
        remote_path="/data/data/com.app/files/evidence.txt",
        local_path=artifact,
        signing_key=signing_key,
    )

    # Tamper with the GCM envelope
    sig_content = json.loads(sig_path.read_text(encoding="utf-8"))
    # Base64 decode, flip a bit, base64 encode
    envelope_bytes = bytearray(base64.b64decode(sig_content["aes256gcm_envelope"]))
    envelope_bytes[0] ^= 0x01
    sig_content["aes256gcm_envelope"] = base64.b64encode(envelope_bytes).decode("ascii")
    sig_path.write_text(json.dumps(sig_content), encoding="utf-8")

    with pytest.raises(CustodyTamperError) as exc_info:
        verify_artifact_seal(sig_path, signing_key=signing_key)
    assert "envelope verification failed" in str(exc_info.value).lower()


def test_custody_sealing_requires_key(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("DFS_SIGNING_KEY", raising=False)
    artifact = tmp_path / "evidence.txt"
    artifact.write_text("evidence", encoding="utf-8")

    with pytest.raises(CustodyConfigError, match="DFS_SIGNING_KEY"):
        seal_artifact(serial="device123", remote_path="/data/evidence.txt", local_path=artifact)


def test_custody_sealing_rejects_short_key(tmp_path: pathlib.Path) -> None:
    artifact = tmp_path / "evidence.txt"
    artifact.write_text("evidence", encoding="utf-8")

    with pytest.raises(CustodyConfigError, match="at least"):
        seal_artifact(
            serial="device123",
            remote_path="/data/evidence.txt",
            local_path=artifact,
            signing_key=b"too-short",
        )


def test_custody_sealing_wrong_key_fails(tmp_path: pathlib.Path) -> None:
    artifact = tmp_path / "evidence.txt"
    artifact.write_text("evidence", encoding="utf-8")
    sig_path = seal_artifact(
        serial="device123",
        remote_path="/data/evidence.txt",
        local_path=artifact,
        signing_key=b"right-key-material-1234567890123456",
    )

    with pytest.raises(CustodyTamperError, match="signature"):
        verify_artifact_seal(sig_path, signing_key=b"wrong-key-material-1234567890123456")


def test_an_unreadable_sealed_file_is_a_tamper_verdict(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``verify_artifact_seal`` converts an unreadable file to ``CustodyTamperError``.

    The single hash helper raises on an unreadable path, and this caller must
    keep reporting a tamper verdict rather than letting a bare ``OSError`` out
    of a verification step.
    """
    import dfs.core.custody as custody_module

    artifact = tmp_path / "evidence.txt"
    artifact.write_text("evidence", encoding="utf-8")
    sig_path = seal_artifact(
        serial="device123",
        remote_path="/data/evidence.txt",
        local_path=artifact,
        signing_key=b"right-key-material-1234567890123456",
    )

    def unreadable(_path: pathlib.Path) -> tuple[str, int]:
        raise PermissionError("access denied")

    monkeypatch.setattr(custody_module, "sha256_file", unreadable)

    with pytest.raises(CustodyTamperError, match="could not be read"):
        verify_artifact_seal(sig_path, signing_key=b"right-key-material-1234567890123456")


def test_custody_sealing_env_key_roundtrip(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DFS_SIGNING_KEY", "env-key-material-123456789012345678")
    artifact = tmp_path / "evidence.txt"
    artifact.write_text("evidence", encoding="utf-8")

    sig_path = seal_artifact(
        serial="device123", remote_path="/data/evidence.txt", local_path=artifact
    )

    assert verify_artifact_seal(sig_path)["status"] == "verified"


def test_a_seal_verified_beside_the_signature_is_not_verified(tmp_path: pathlib.Path) -> None:
    """Moving a case is not tampering, but the verdict may not name the wrong file.

    When the recorded path was gone, verification silently switched to a file of
    the same name next to the ``.sig`` and answered ``verified`` — so a copy the
    examiner placed there passed for the object the seal never named.
    """
    import shutil

    evidence_dir = tmp_path / "a"
    evidence_dir.mkdir()
    artifact = evidence_dir / "x.bin"
    artifact.write_bytes(b"original evidence")
    signing_key = b"very-secure-signing-key-123456789"
    sig_path = seal_artifact(
        serial="device123",
        remote_path="/data/x.bin",
        local_path=artifact,
        signing_key=signing_key,
    )

    moved_dir = tmp_path / "moved"
    moved_dir.mkdir()
    shutil.move(str(artifact), str(moved_dir / "x.bin"))
    shutil.move(str(sig_path), str(moved_dir / sig_path.name))

    res = verify_artifact_seal(moved_dir / sig_path.name, signing_key=signing_key)

    assert res["status"] == "verified-elsewhere"
    assert res["recorded_path"] == str(artifact)
    assert res["verified_path"] == str(moved_dir / "x.bin")
