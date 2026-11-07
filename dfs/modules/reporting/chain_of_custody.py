from __future__ import annotations

import dataclasses
import hashlib
import json
import pathlib
import shutil
import time
from typing import Any

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from dfs.core.hashing import sha256_file
from dfs.core.process_runner import run_process
from dfs.core.security import write_private_key


@dataclasses.dataclass(frozen=True)
class EvidenceItem:
    name: str
    path: str
    sha256: str | None = None
    category: str | None = None
    source_command: str | None = None
    device_serial: str | None = None
    collected_at_utc: str | None = None
    size_bytes: int | None = None
    integrity_status: str | None = None
    metadata: dict[str, Any] = dataclasses.field(default_factory=dict)
    description: str | None = None


def build_chain_of_custody_payload(
    *,
    case_id: str,
    examiner: str,
    notes: str | None,
    evidence: list[EvidenceItem],
) -> dict[str, Any]:
    generated_at = time.strftime("%Y-%m-%d %H:%M:%S %z")
    previous_hash = "0" * 64
    entries: list[dict[str, Any]] = []
    for index, item in enumerate(evidence, start=1):
        resolved = _resolved_evidence(item)
        payload = {
            "index": index,
            "case_id": case_id,
            "examiner": examiner,
            "name": resolved.name,
            "path": resolved.path,
            "sha256": resolved.sha256,
            "category": resolved.category,
            "source_command": resolved.source_command,
            "device_serial": resolved.device_serial,
            "collected_at_utc": resolved.collected_at_utc,
            "size_bytes": resolved.size_bytes,
            "integrity_status": resolved.integrity_status,
            "metadata": resolved.metadata,
            "description": resolved.description,
            "previous_hash": previous_hash,
        }
        entry_hash = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        entries.append({**payload, "entry_hash": entry_hash})
        previous_hash = entry_hash
    verification = verify_chain_of_custody(entries)
    return {
        "case_id": case_id,
        "examiner": examiner,
        "generated_at": generated_at,
        "notes": notes,
        "entry_count": len(entries),
        "chain_head_sha256": previous_hash if entries else None,
        "entries": entries,
        "verification": verification,
    }


def generate_chain_of_custody(
    *,
    case_id: str,
    examiner: str,
    notes: str | None,
    evidence: list[EvidenceItem],
) -> str:
    payload = build_chain_of_custody_payload(
        case_id=case_id, examiner=examiner, notes=notes, evidence=evidence
    )
    lines: list[str] = []
    lines.append("Chain of Custody")
    lines.append("")
    lines.append(f"Case ID: {case_id}")
    lines.append(f"Examiner: {examiner}")
    lines.append(f"Generated: {payload['generated_at']}")
    if payload.get("chain_head_sha256"):
        lines.append(f"Chain head SHA256: {payload['chain_head_sha256']}")
    verification = payload.get("verification") or {}
    if isinstance(verification, dict):
        lines.append(f"Chain verification: {verification.get('status', 'unknown')}")
        missing = verification.get("missing_entries") or []
        if missing:
            # The linkage held, but these bytes were not available to check.
            lines.append(f"Missing evidence files: {len(missing)} ({', '.join(missing)})")
    lines.append("")
    if notes:
        lines.append("Notes:")
        lines.append(notes)
        lines.append("")
    lines.append("Evidence:")
    for entry in payload["entries"]:
        lines.append(f"- {entry['name']}")
        lines.append(f"  Path: {entry['path']}")
        if entry.get("category"):
            lines.append(f"  Category: {entry['category']}")
        if entry.get("description"):
            lines.append(f"  Description: {entry['description']}")
        if entry.get("source_command"):
            lines.append(f"  Source command: {entry['source_command']}")
        if entry.get("device_serial"):
            lines.append(f"  Device serial: {entry['device_serial']}")
        if entry.get("collected_at_utc"):
            lines.append(f"  Collected: {entry['collected_at_utc']}")
        if entry.get("size_bytes") is not None:
            lines.append(f"  Size: {entry['size_bytes']} bytes")
        if entry.get("sha256"):
            lines.append(f"  SHA256: {entry['sha256']}")
        if entry.get("integrity_status"):
            lines.append(f"  Integrity status: {entry['integrity_status']}")
        lines.append(f"  Previous hash: {entry['previous_hash']}")
        lines.append(f"  Entry hash: {entry['entry_hash']}")
    lines.append("")
    return "\n".join(lines)


def write_chain_of_custody(text: str, output_path: pathlib.Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(text, encoding="utf-8")


def verify_chain_of_custody(entries: list[dict[str, Any]]) -> dict[str, Any]:
    missing = _missing_entries(entries)
    previous_hash = "0" * 64
    for index, entry in enumerate(entries, start=1):
        if str(entry.get("previous_hash") or "") != previous_hash:
            return {
                "status": "invalid",
                "entry_index": index,
                "reason": "previous-hash-mismatch",
                "missing_count": len(missing),
                "missing_entries": missing,
            }
        payload = {key: value for key, value in entry.items() if key != "entry_hash"}
        recalculated = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        if str(entry.get("entry_hash") or "") != recalculated:
            return {
                "status": "invalid",
                "entry_index": index,
                "reason": "entry-hash-mismatch",
                "missing_count": len(missing),
                "missing_entries": missing,
            }
        previous_hash = recalculated
    return {
        "status": "verified",
        "entry_count": len(entries),
        "chain_head_sha256": previous_hash if entries else None,
        "missing_count": len(missing),
        "missing_entries": missing,
    }


def generate_examiner_keypair(
    output_dir: pathlib.Path, key_name: str = "examiner"
) -> tuple[pathlib.Path, pathlib.Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    priv_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pub_key = priv_key.public_key()

    priv_path = output_dir / f"{key_name}_private.pem"
    pub_path = output_dir / f"{key_name}_public.pem"

    priv_bytes = priv_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    pub_bytes = pub_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    # The key authenticates every signed report and certification, so it is
    # owner-only from the moment it exists, the same rule the snapshot key
    # follows.
    write_private_key(priv_path, priv_bytes)
    pub_path.write_bytes(pub_bytes)
    return priv_path, pub_path


def sign_file_with_rsa(
    file_path: pathlib.Path,
    private_key_path: pathlib.Path,
    *,
    signature_path: pathlib.Path | None = None,
) -> pathlib.Path:
    if signature_path is None:
        signature_path = file_path.with_suffix(file_path.suffix + ".sig")

    priv_bytes = private_key_path.read_bytes()
    priv_key = serialization.load_pem_private_key(priv_bytes, password=None)
    data = file_path.read_bytes()

    if not isinstance(priv_key, rsa.RSAPrivateKey):
        raise ValueError("Unsupported key type, expected RSA private key")

    sig = priv_key.sign(
        data,
        padding.PSS(
            mgf=padding.MGF1(hashes.SHA256()),
            salt_length=padding.PSS.MAX_LENGTH,
        ),
        hashes.SHA256(),
    )
    signature_path.write_bytes(sig)
    return signature_path


def verify_report_signature(
    report_path: pathlib.Path,
    signature_path: pathlib.Path,
    public_key_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    if not report_path.exists() or not signature_path.exists():
        return {"status": "error", "reason": "file-not-found"}

    if public_key_path is not None and public_key_path.exists():
        try:
            pub_bytes = public_key_path.read_bytes()
            pub_key = serialization.load_pem_public_key(pub_bytes)
            if not isinstance(pub_key, rsa.RSAPublicKey):
                return {"status": "error", "reason": "invalid-public-key"}
            sig = signature_path.read_bytes()
            data = report_path.read_bytes()
            pub_key.verify(
                sig,
                data,
                padding.PSS(
                    mgf=padding.MGF1(hashes.SHA256()),
                    salt_length=padding.PSS.MAX_LENGTH,
                ),
                hashes.SHA256(),
            )
            return {
                "status": "verified",
                "algorithm": "RSA-PSS-SHA256",
                "public_key": str(public_key_path),
            }
        except Exception as exc:
            return {
                "status": "invalid",
                "reason": "signature-verification-failed",
                "error": str(exc),
            }

    executable = shutil.which("gpg") or shutil.which("gpg2")
    if executable is None:
        return {"status": "unavailable", "reason": "verifier-not-found"}

    cmd = [executable, "--batch", "--verify", str(signature_path), str(report_path)]
    res = run_process(cmd, timeout_s=30.0)
    if res.return_code == 0:
        return {"status": "verified", "algorithm": "GPG", "stdout": res.stdout.strip()}
    return {"status": "invalid", "reason": "gpg-verify-failed", "stderr": res.stderr.strip()[:400]}


def sign_report_file(
    output_path: pathlib.Path,
    *,
    key_id: str | None = None,
    armor: bool = True,
    private_key_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Sign *output_path*, with an RSA key when one is given and gpg otherwise.

    ``armor`` applies to the gpg branch: only gpg produces an ASCII-armoured
    OpenPGP signature, so only that branch writes ``.asc``. The RSA branch writes
    raw RSA-PSS bytes to ``.sig`` and reports ``"armor": False``, because naming
    binary bytes ``.asc`` made a verifier that trusts the suffix (gpg does) reject
    a signature that is valid.
    """
    if private_key_path is not None and private_key_path.exists():
        try:
            sig_path = output_path.with_suffix(output_path.suffix + ".sig")
            sign_file_with_rsa(output_path, private_key_path, signature_path=sig_path)
            return {
                "status": "signed",
                "signature_path": str(sig_path),
                "algorithm": "RSA-PSS-SHA256",
                "armor": False,
                "private_key": str(private_key_path),
            }
        except Exception as exc:
            return {"status": "error", "reason": "rsa-sign-failed", "error": str(exc)}

    executable = shutil.which("gpg") or shutil.which("gpg2")
    if executable is None:
        return {"status": "unavailable", "reason": "gpg-not-found"}
    signature_path = output_path.with_suffix(output_path.suffix + (".asc" if armor else ".sig"))
    command = [executable, "--batch", "--yes", "--detach-sign"]
    if armor:
        command.append("--armor")
    if key_id:
        command.extend(["--local-user", key_id])
    command.extend(["--output", str(signature_path), str(output_path)])
    result = run_process(command, timeout_s=60.0)
    if result.return_code != 0:
        return {
            "status": "error",
            "reason": "gpg-sign-failed",
            "stderr": result.stderr.strip()[:400],
            "command": command,
        }
    return {
        "status": "signed",
        "signature_path": str(signature_path),
        "command": command,
        "armor": armor,
        "key_id": key_id,
    }


def _missing_entries(entries: list[dict[str, Any]]) -> list[str]:
    """Name every ledger entry whose named file is not present.

    The chain check is about the ledger's own linkage. Whether the bytes an
    entry describes can still be produced is a different question, and this is
    the list that keeps the two from being read as one.
    """
    return [
        str(entry.get("name") or entry.get("path") or "unnamed")
        for entry in entries
        if str(entry.get("integrity_status") or "").lower() == "missing"
    ]


def _resolved_evidence(item: EvidenceItem) -> EvidenceItem:
    sha256 = item.sha256
    path = pathlib.Path(item.path)
    size_bytes = item.size_bytes
    integrity_status = item.integrity_status
    if path.exists() and path.is_file():
        if sha256 is None:
            try:
                sha256 = sha256_file(path)[0]
            except OSError:
                sha256 = None
        if size_bytes is None:
            try:
                size_bytes = path.stat().st_size
            except OSError:
                size_bytes = None
    elif not path.exists() and integrity_status is None:
        # A recorded hash for bytes that are not here is still a record of what
        # was collected; the entries table must say the file is gone, so the
        # exhibit's seal cannot be read as "these bytes were checked".
        integrity_status = "missing"
    return dataclasses.replace(
        item,
        sha256=sha256,
        size_bytes=size_bytes,
        integrity_status=integrity_status,
    )
