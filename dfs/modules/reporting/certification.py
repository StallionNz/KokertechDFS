"""The certification document a FRE 902(14) tender needs.

Rule 902(14) admits a copy of device data as self-authenticating only when it is
"authenticated by a process of digital identification". For a tool, that process
is: name the bytes, name the hash, name who read them, name the program and its
version, and name the interval — then hand over something a signature can cover.
This module builds that document and nothing else; the hashes and the verdicts
come from the case record, and the caller must not embellish them.

Signing is only meaningful when the signature covers exactly the bytes an
examiner keeps, so a certification is written as canonical JSON (keys sorted,
compact separators, UTF-8) and carries a digest over its own body — the body
being every top-level key except ``digest``. A detached signature over the file
therefore covers the body the digest names, and either one can be checked
against the other.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any

#: What a reader is looking at. A later version may add fields; the kind is how
#: a consumer knows which shape it holds without guessing from the file name.
CERTIFICATION_KIND = "dfs-certification"
CERTIFICATION_VERSION = 1

#: How ``digest.value`` is computed, stated in the document so a verifier does
#: not have to read this module to reproduce it.
CANONICALIZATION = "RFC 8785-style JSON: keys sorted, compact separators, UTF-8"

STATEMENT = (
    "Each artifact listed below was read from the case record named here and "
    "re-hashed with SHA-256 at the time this document was generated. The "
    "recorded hash is the value stored when the artifact was registered; the "
    "current hash is the value of the bytes in the workspace at generation. A "
    "pair of equal values is the process of digital identification described by "
    "Federal Rule of Evidence 902(14); a pair that differs is recorded as such "
    "and is not certified as unchanged. The artifact status column, the case "
    "record verdict and the advisory state what was found, including absence and "
    "failure to read. This document makes a statement about the bytes it lists "
    "and about no others."
)


def canonical_json(value: object) -> bytes:
    """Return *value* as the bytes a certification is written and signed as."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def parse_utc_instant(value: str, *, flag: str) -> str:
    """Return *value* as a UTC ISO-8601 instant, or raise ``ValueError``.

    A bare instant (no offset) is read as UTC rather than as local time: an
    examiner's window is a legal interval, and silently applying the
    workstation's zone would move it by hours without saying so. The refusal
    names *flag* so the message points at the argument that has to change.
    """
    text = value.strip()
    if not text:
        raise ValueError(f"{flag} is empty; give an ISO-8601 UTC instant")
    try:
        parsed = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(
            f"{flag} is not an ISO-8601 instant ({value!r}); give e.g. 2026-10-01T00:00:00+00:00"
        ) from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.UTC)
    return parsed.astimezone(dt.UTC).isoformat()


def build_certification_payload(
    *,
    case: Mapping[str, Any],
    examiner: str,
    tool: Mapping[str, Any],
    window: Mapping[str, Any],
    artifacts: Sequence[Mapping[str, Any]],
    verdict: Mapping[str, Any],
    generated_at_utc: str,
    notes: str | None = None,
    statement: str = STATEMENT,
) -> dict[str, Any]:
    """Return the certification document, including its own digest.

    ``artifacts`` and ``verdict`` are the case record's findings as built by
    :func:`dfs.core._case_reporting.case_certification_report`. Nothing here
    decides whether the evidence is intact — that is the record's answer, and
    re-deciding it from the same numbers would be a second opinion nobody asked
    for.
    """
    body: dict[str, Any] = {
        "certification": {"kind": CERTIFICATION_KIND, "version": CERTIFICATION_VERSION},
        "case": dict(case),
        "examiner": examiner,
        "tool": dict(tool),
        "window": dict(window),
        "generated_at_utc": generated_at_utc,
        "statement": statement,
        "notes": notes,
        "artifacts": [dict(row) for row in artifacts],
        "verdict": dict(verdict),
    }
    digest = hashlib.sha256(canonical_json(body)).hexdigest()
    return {
        **body,
        "digest": {
            "algorithm": "SHA-256",
            "canonicalization": CANONICALIZATION,
            "covers": "every top-level key except 'digest'",
            "value": digest,
        },
    }


def render_certification_text(payload: Mapping[str, Any]) -> str:
    """Render *payload* as the plain-text form of the same certification."""
    case = payload.get("case") or {}
    tool = payload.get("tool") or {}
    window = payload.get("window") or {}
    verdict = payload.get("verdict") or {}
    digest = payload.get("digest") or {}
    counts = verdict.get("artifact_status_counts") or {}
    counts_line = (
        f"- Artifacts: {', '.join(f'{name} {count}' for name, count in sorted(counts.items()))}"
        if counts
        else "- Artifacts: none registered"
    )

    lines = [
        "Certification of Digital Identification (FRE 902(14))",
        "",
        f"Case ID: {case.get('case_id')}",
        f"Case title: {case.get('title')}",
        f"Examiner: {payload.get('examiner')}",
        f"Tool: {tool.get('name')} v{tool.get('version')} "
        f"(engine {tool.get('engine')} v{tool.get('engine_version')})",
        f"Generated (UTC): {payload.get('generated_at_utc')}",
        f"Window (UTC): {window.get('start_utc')} to {window.get('end_utc')} "
        f"(from {window.get('source')})",
        "",
        "Statement:",
        str(payload.get("statement") or ""),
        "",
        "Verdict:",
        f"- Case record: {verdict.get('case_record_status')}",
        f"- Custody chain: {verdict.get('custody_chain_status')}",
        f"- Audit trail: {verdict.get('audit_trail_status')}",
        counts_line,
        f"- Advisory: {verdict.get('advisory')}",
        "",
        "Artifacts:",
    ]
    for row in payload.get("artifacts") or []:
        lines.extend(
            [
                f"- {row.get('artifact_id')} · {row.get('name')}",
                f"  Category: {row.get('category')}",
                f"  Source command: {row.get('source_command')}",
                f"  Device serial: {row.get('device_serial') or 'n/a'}",
                f"  Collected (UTC): {row.get('collected_at_utc')}",
                f"  Size: {row.get('size_bytes')} bytes",
                f"  Recorded SHA256: {row.get('recorded_sha256')}",
                f"  Current SHA256: {row.get('current_sha256') or 'n/a'}",
                f"  Status: {row.get('status')}",
            ]
        )
    notes = payload.get("notes")
    if notes:
        lines.extend(["", "Notes:", str(notes)])
    lines.extend(
        [
            "",
            f"Document digest ({digest.get('algorithm')}): {digest.get('value')}",
            f"Digest covers: {digest.get('covers')} ({digest.get('canonicalization')})",
            "",
        ]
    )
    return "\n".join(lines)
