"""Acquisition outcomes: tell "nothing was there" apart from "we could not read it".

Six acquisition paths collapsed *the read failed* into *there is nothing there*
by swallowing the exception and returning the same empty dict or list a device
with genuinely no such artefact would produce (scan finding F-4). For a tool whose
output is evidence that is a correctness defect: the report could not distinguish
"this device has no lock screen" from "we could not read this device", so it
asserted what it had not read.

The fix is a third outcome, not six repaired ``except`` blocks. A two-valued
result cannot express "failed", which is why the emptiness of a container kept
getting overloaded — and why the same defect would reappear at the next
acquisition path anyone writes.

Two conventions keep the state hard to ignore:

* every converted result carries ``status`` and ``acquisition_errors``, and the
  fields have no defaults, so a new caller must state what happened rather than
  inherit a silent ``ok``;
* :func:`collect_acquisition_failures` walks a report payload for those fields,
  so the state reaches the case report instead of stopping at the module that
  produced it.
"""

from __future__ import annotations

import dataclasses
import enum
from collections.abc import Mapping, Sequence
from typing import Any

from dfs.core.logging import get_logger

__all__ = [
    "AcquisitionError",
    "AcquisitionLog",
    "AcquisitionStatus",
    "collect_acquisition_failures",
    "resolve_status",
    "summarize_acquisition",
]

#: How deep :func:`collect_acquisition_failures` walks a payload. Report payloads
#: nest a finding's own payload a few levels deep; anything deeper is a defect in
#: the payload rather than something to explore forever.
_MAX_SCAN_DEPTH = 8

#: Upper bound on failures collected from one payload.
_MAX_FINDINGS = 50


class AcquisitionStatus(enum.StrEnum):
    """Whether a source was read, read and empty, or not read at all."""

    OK = "ok"
    """Read, and there was something there."""

    EMPTY = "empty"
    """Read, and there was genuinely nothing there."""

    FAILED = "failed"
    """Not read. The result may be incomplete and must not be reported as an absence."""


@dataclasses.dataclass(frozen=True)
class AcquisitionError:
    """One source that could not be read."""

    source: str
    operation: str
    error: str

    @classmethod
    def from_exception(
        cls, *, source: str, operation: str, error: BaseException
    ) -> AcquisitionError:
        """Build an entry from a caught exception, keeping its type and message."""
        return cls(source=source, operation=operation, error=f"{type(error).__name__}: {error}")

    def to_dict(self) -> dict[str, str]:
        """Return a JSON-serializable form for evidence payloads."""
        return {"source": self.source, "operation": self.operation, "error": self.error}


def resolve_status(*, found: bool, errors: Sequence[Any] | None = None) -> AcquisitionStatus:
    """Return the outcome for a read that produced ``found`` and recorded ``errors``.

    Any recorded failure wins: a result assembled without one of its sources is
    not a clean result, whether or not the other sources returned data.
    """
    if errors:
        return AcquisitionStatus.FAILED
    return AcquisitionStatus.OK if found else AcquisitionStatus.EMPTY


class AcquisitionLog:
    """Collects the sources an acquisition could not read, and logs each at warning.

    Sites that used to ``except Exception: pass`` record here instead, so a
    failure is visible in the log *and* carried into the result.
    """

    def __init__(self, *, subject: str) -> None:
        """Create a log for one acquisition path.

        Args:
            subject: The acquisition being attempted, e.g. ``"lockscreen_audit"``.
        """
        self.subject = subject
        self.errors: list[AcquisitionError] = []
        self._log = get_logger()

    def record(self, *, source: str, operation: str, error: BaseException) -> AcquisitionError:
        """Record a failed read and emit a warning naming the source."""
        entry = AcquisitionError.from_exception(source=source, operation=operation, error=error)
        self.errors.append(entry)
        self._log.warning(
            "acquisition_failed",
            subject=self.subject,
            source=source,
            operation=operation,
            error=entry.error,
        )
        return entry

    @property
    def failed(self) -> bool:
        """True when at least one source could not be read."""
        return bool(self.errors)

    def status(self, *, found: bool) -> AcquisitionStatus:
        """Return the outcome for this acquisition, given whether it found anything."""
        return resolve_status(found=found, errors=self.errors)

    def as_dicts(self) -> list[dict[str, str]]:
        """Return the recorded failures as JSON-serializable dicts."""
        return [entry.to_dict() for entry in self.errors]

    def sources(self) -> list[str]:
        """Return the distinct sources that could not be read, in first-seen order."""
        seen: dict[str, None] = {}
        for entry in self.errors:
            seen.setdefault(entry.source, None)
        return list(seen)

    def summary(self) -> str | None:
        """Return a human phrase for the failures, or ``None`` when there were none."""
        count = len(self.errors)
        if count == 0:
            return None
        noun = "source" if count == 1 else "sources"
        return f"{count} {noun} unreadable"


def _is_sequence(value: Any) -> bool:
    return isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray))


def collect_acquisition_failures(
    payload: Any, *, limit: int = _MAX_FINDINGS
) -> list[dict[str, str]]:
    """Walk a report payload for recorded acquisition failures.

    Finds them wherever the payload nests them: an ``acquisition_errors`` list on
    any mapping, or a ``status`` of ``"failed"``. Both spellings are accepted
    because a module may record a failure without building a full result, and
    because a payload written before this module existed carries only ``status``.
    """
    failures: list[dict[str, str]] = []
    stack: list[tuple[Any, int]] = [(payload, 0)]
    while stack and len(failures) < limit:
        node, depth = stack.pop()
        if depth > _MAX_SCAN_DEPTH:
            continue
        if isinstance(node, Mapping):
            recorded = node.get("acquisition_errors")
            items = (
                [item for item in recorded if isinstance(item, Mapping)]
                if _is_sequence(recorded)
                else []
            )
            if items:
                for item in items:
                    failures.append(
                        {
                            "source": str(item.get("source") or node.get("source") or "unknown"),
                            "operation": str(item.get("operation") or "acquire"),
                            "error": str(item.get("error") or "recorded without a message"),
                        }
                    )
                    if len(failures) >= limit:
                        break
            elif str(node.get("status") or "").lower() == AcquisitionStatus.FAILED.value:
                failures.append(
                    {
                        "source": str(node.get("source") or node.get("id") or "unknown"),
                        "operation": "acquire",
                        "error": "reported as failed without a recorded error",
                    }
                )
            for value in node.values():
                stack.append((value, depth + 1))
        elif _is_sequence(node):
            for item in node:
                stack.append((item, depth + 1))
    return failures[:limit]


def summarize_acquisition(payload: Any) -> dict[str, Any]:
    """Summarize a payload's acquisition failures for the report context.

    ``status`` is ``"complete"`` when every source was read and ``"partial"`` when
    at least one was not — the wording a report needs so that a partly-read case
    does not render as a clean result.
    """
    failures = collect_acquisition_failures(payload)
    if not failures:
        return {
            "status": "complete",
            "failed_count": 0,
            "sources": [],
            "failures": [],
            "summary": None,
        }
    seen: dict[str, None] = {}
    for failure in failures:
        seen.setdefault(failure["source"], None)
    noun = "source" if len(failures) == 1 else "sources"
    return {
        "status": "partial",
        "failed_count": len(failures),
        "sources": list(seen),
        "failures": failures,
        "summary": f"partial: {len(failures)} {noun} unreadable",
    }
