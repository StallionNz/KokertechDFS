from __future__ import annotations

import dataclasses
import math
import pathlib
import re
import zipfile
from collections import Counter
from typing import Any

from dfs.core.acquisition import AcquisitionLog, AcquisitionStatus

__all__ = [
    "SecretMatch",
    "SecretScanResult",
    "mask_secret",
    "scan_archive_for_secrets",
    "scan_archive_with_status",
    "scan_text_for_secrets",
    "shannon_entropy",
]


class SecretScanTruncated(Exception):
    """The scan stopped at its entry cap before reaching the end of the archive.

    Recorded through the scan's ``AcquisitionLog`` so the result cannot report
    ``empty`` for a walk that never finished (scan F-5). It is an exception so
    the log entry carries a type and a message like every other failure there,
    not because anything below meant to fail.
    """


@dataclasses.dataclass(frozen=True)
class SecretMatch:
    provider: str
    title: str
    preview: str
    severity: str
    file: str
    line: int | None = None


@dataclasses.dataclass(frozen=True)
class SecretScanResult:
    """The outcome of an archive secret scan.

    A scan that could not read the archive used to return the same empty list as
    a scan that read it and found nothing (scan finding F-4).
    """

    matches: list[SecretMatch]
    status: AcquisitionStatus
    acquisition_errors: list[dict[str, str]]

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable form."""
        return {
            "status": self.status.value,
            "acquisition_errors": self.acquisition_errors,
            "matches": [dataclasses.asdict(match) for match in self.matches],
        }


def shannon_entropy(data: str) -> float:
    if not data:
        return 0.0
    length = len(data)
    counts = Counter(data)
    return -sum((count / length) * math.log2(count / length) for count in counts.values())


def mask_secret(value: str) -> str:
    s = value.strip()
    if len(s) <= 8:
        return "****"
    return f"{s[:4]}...{s[-4:]}"


_SECRET_RULES = (
    (
        "aws",
        "AWS Access Key ID",
        re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
        "high",
        2.5,
    ),
    (
        "google_api",
        "Google or Firebase API Key",
        re.compile(r"\bAIza[0-9A-Za-z\-_]{30,36}\b"),
        "high",
        3.0,
    ),
    (
        "github_token",
        "GitHub Personal Access Token",
        re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[0-9a-zA-Z]{30,40}\b"),
        "critical",
        3.0,
    ),
    (
        "stripe_key",
        "Stripe Live API Key",
        re.compile(r"\b(?:sk_live|rk_live)_[0-9a-zA-Z]{24,34}\b"),
        "critical",
        3.0,
    ),
    (
        "slack_token",
        "Slack Bot or App Token",
        re.compile(r"\bxox[baprs]-[0-9a-zA-Z]{10,48}\b"),
        "high",
        2.8,
    ),
    (
        "slack_webhook",
        "Slack Incoming Webhook",
        re.compile(
            r"https://hooks\.slack\.com/services/T[0-9A-Z]{8,}/B[0-9A-Z]{8,}/[0-9a-zA-Z]{24}"
        ),
        "high",
        0.0,
    ),
    (
        "jwt",
        "JSON Web Token (JWT)",
        re.compile(r"\beyJ[A-Za-z0-9\-_=]+\.eyJ[A-Za-z0-9\-_=]+\.[A-Za-z0-9\-_+/=]{10,}\b"),
        "medium",
        3.5,
    ),
    (
        "private_key",
        "Embedded Private Key Header",
        re.compile(r"-----BEGIN (?:RSA|EC|DSA|OPENSSH|PGP|ENCRYPTED)?\s?PRIVATE KEY[^\n]*-----"),
        "critical",
        0.0,
    ),
    (
        "generic_secret",
        "Generic High-Entropy API Secret Assignment",
        re.compile(
            r"""(?i)(?:api[_-]?key|client[_-]?secret|auth[_-]?token|app[_-]?secret)\s*[:=]\s*['"]([0-9a-zA-Z\-_]{16,64})['"]"""
        ),
        "medium",
        3.2,
    ),
)

#: Largest decompressed entry the secret scan will read. An APK is untrusted by
#: definition, so one deflated entry that expands to gigabytes is the classic
#: zip-bomb shape; the scan used to read every candidate entry whole (scan F-3).
#: The file-count cap in :func:`scan_archive_with_status` bounds how many entries
#: are read, not how large one of them is.
MAX_ENTRY_BYTES = 8 * 1024 * 1024

_TEXT_EXTENSIONS = {
    ".xml",
    ".json",
    ".txt",
    ".properties",
    ".js",
    ".html",
    ".cfg",
    ".conf",
    ".yaml",
    ".yml",
}


def scan_text_for_secrets(text: str, filename: str = "") -> list[SecretMatch]:
    matches: list[SecretMatch] = []
    seen: set[tuple[str, str]] = set()

    lines = text.splitlines()
    for line_idx, line in enumerate(lines, start=1):
        for provider, title, pattern, severity, min_entropy in _SECRET_RULES:
            for m in pattern.finditer(line):
                val = m.group(1) if m.groups() else m.group(0)
                if min_entropy > 0.0 and shannon_entropy(val) < min_entropy:
                    continue
                masked = mask_secret(val)
                key = (provider, masked)
                if key not in seen:
                    seen.add(key)
                    matches.append(
                        SecretMatch(
                            provider=provider,
                            title=title,
                            preview=masked,
                            severity=severity,
                            file=filename,
                            line=line_idx,
                        )
                    )
    return matches


def scan_archive_for_secrets(apk_path: pathlib.Path, max_files: int = 500) -> list[SecretMatch]:
    """Return the secret matches in *apk_path*.

    Lossy by design for callers that only want the findings: use
    :func:`scan_archive_with_status` when a scan that could not read the archive
    must not be reported as a clean scan.
    """
    return scan_archive_with_status(apk_path, max_files=max_files).matches


def scan_archive_with_status(apk_path: pathlib.Path, max_files: int = 500) -> SecretScanResult:
    """Return the secret matches in *apk_path* along with whether it was readable."""
    acquisitions = AcquisitionLog(subject="apk_secret_scan")
    matches: list[SecretMatch] = []
    seen: set[tuple[str, str]] = set()

    try:
        with zipfile.ZipFile(apk_path, "r") as z:
            count = 0
            for name in z.namelist():
                lower_name = name.lower()
                suffix = pathlib.PurePosixPath(name).suffix.lower()
                is_candidate = (
                    suffix in _TEXT_EXTENSIONS
                    or lower_name.startswith("assets/")
                    or lower_name.startswith("res/raw/")
                    or lower_name.endswith("classes.dex")
                )
                if not is_candidate:
                    continue

                count += 1
                if count > max_files:
                    # Stop where the cap says to stop, but say that we did: a
                    # bounded scan that keeps quiet is indistinguishable from a
                    # complete scan that found nothing (scan F-5).
                    acquisitions.record(
                        source=f"{apk_path}::{name}",
                        operation="scan archive entry cap",
                        error=SecretScanTruncated(
                            f"entry cap of {max_files} reached before {name}; "
                            "the rest of the archive was not scanned"
                        ),
                    )
                    break

                declared_size = int(z.getinfo(name).file_size or 0)
                if declared_size > MAX_ENTRY_BYTES:
                    # Declared size is enough to refuse the read: the point is not to
                    # allocate the bytes and then complain about them.
                    acquisitions.record(
                        source=f"{apk_path}::{name}",
                        operation="scan archive entry size cap",
                        error=SecretScanTruncated(
                            f"entry declares {declared_size} bytes, over the "
                            f"{MAX_ENTRY_BYTES}-byte ceiling; it was not scanned"
                        ),
                    )
                    continue

                try:
                    # Bounded even when the central directory understates the size,
                    # so a lying header cannot turn into an unbounded allocation. An
                    # entry that trips the bound is skipped rather than scanned in
                    # part: half a file is not evidence about the whole.
                    with z.open(name) as handle:
                        data = handle.read(MAX_ENTRY_BYTES + 1)
                    if len(data) > MAX_ENTRY_BYTES:
                        acquisitions.record(
                            source=f"{apk_path}::{name}",
                            operation="scan archive entry size cap",
                            error=SecretScanTruncated(
                                f"entry exceeds the {MAX_ENTRY_BYTES}-byte ceiling when read; "
                                "it was not scanned"
                            ),
                        )
                        continue
                    text = data.decode("utf-8", errors="ignore")
                    file_matches = scan_text_for_secrets(text, filename=name)
                    for fm in file_matches:
                        key = (fm.provider, fm.preview)
                        if key not in seen:
                            seen.add(key)
                            matches.append(fm)
                except Exception as exc:
                    # An unreadable entry used to be skipped silently, so the
                    # findings list simply had one fewer source behind it.
                    acquisitions.record(
                        source=f"{apk_path}::{name}",
                        operation="read archive entry",
                        error=exc,
                    )
                    continue
    except Exception as exc:
        # Was `except Exception: pass`: an archive that could not be opened at all
        # was reported as an APK with no hardcoded secrets.
        acquisitions.record(source=str(apk_path), operation="open and scan archive", error=exc)

    # ``AcquisitionLog.status`` already reports a recorded failure as FAILED, so
    # a truncated scan cannot come back as EMPTY whatever it matched.
    return SecretScanResult(
        matches=matches,
        status=acquisitions.status(found=bool(matches)),
        acquisition_errors=acquisitions.as_dicts(),
    )
