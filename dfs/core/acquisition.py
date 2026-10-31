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
import itertools
from collections import deque
from collections.abc import Iterator, Mapping, Sequence
from typing import Any

from dfs.core.logging import get_logger

__all__ = [
    "AcquisitionError",
    "AcquisitionLog",
    "AcquisitionStatus",
    "collect_acquisition_failures",
    "iter_acquisition_failures",
    "resolve_status",
    "summarize_acquisition",
]

#: How deep :func:`collect_acquisition_failures` walks a payload. Report payloads
#: nest a finding's own payload a few levels deep; anything deeper is a defect in
#: the payload rather than something to explore forever.
_MAX_SCAN_DEPTH = 8

#: Upper bound on failures *carried* from one payload. It is a display cap, not a
#: count: the walk visits the whole payload so the report can state how many
#: failures exist, and only the first :data:`_MAX_FINDINGS` are kept as detail.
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


def iter_acquisition_failures(payload: Any) -> Iterator[dict[str, str]]:
    """Yield every recorded acquisition failure in a payload, shallowest first.

    Finds them wherever the payload nests them: an ``acquisition_errors`` list on
    any mapping, or a ``status`` of ``"failed"``. Both spellings are accepted
    because a module may record a failure without building a full result, and
    because a payload written before this module existed carries only ``status``.

    The walk visits the whole payload — it is the caller that decides how many to
    keep — and goes breadth first, so a deep branch cannot crowd a top-level
    failure out of a report that only shows the first few.
    """
    queue: deque[tuple[Any, int]] = deque([(payload, 0)])
    while queue:
        node, depth = queue.popleft()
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
                    yield {
                        "source": str(item.get("source") or node.get("source") or "unknown"),
                        "operation": str(item.get("operation") or "acquire"),
                        "error": str(item.get("error") or "recorded without a message"),
                    }
            elif str(node.get("status") or "").lower() == AcquisitionStatus.FAILED.value:
                yield {
                    "source": str(node.get("source") or node.get("id") or "unknown"),
                    "operation": "acquire",
                    "error": "reported as failed without a recorded error",
                }
            for value in node.values():
                queue.append((value, depth + 1))
        elif _is_sequence(node):
            for item in node:
                queue.append((item, depth + 1))


def collect_acquisition_failures(
    payload: Any, *, limit: int = _MAX_FINDINGS
) -> list[dict[str, str]]:
    """Collect at most ``limit`` acquisition failures from a report payload.

    The result is a bounded display slice of :func:`iter_acquisition_failures`.
    Use :func:`summarize_acquisition` when the answer needs the total as well,
    because a slice length is not a count.
    """
    if limit <= 0:
        return []
    return list(itertools.islice(iter_acquisition_failures(payload), limit))


def summarize_acquisition(payload: Any, *, limit: int = _MAX_FINDINGS) -> dict[str, Any]:
    """Summarize a payload's acquisition failures for the report context.

    ``status`` is ``"complete"`` when every source was read and ``"partial"`` when
    at least one was not — the wording a report needs so that a partly-read case
    does not render as a clean result.

    ``failed_total`` is every failure the walk found and ``failures`` carries the
    first ``limit`` of them; ``failed_count`` is the length of that display slice,
    not the case's failure count. ``failures_truncated`` says the two differ, and
    ``summary`` names both numbers so a rendered report cannot present the cap as
    the total.
    """
    seen: dict[str, None] = {}
    failures: list[dict[str, str]] = []
    total = 0
    for failure in iter_acquisition_failures(payload):
        total += 1
        seen.setdefault(failure["source"], None)
        if len(failures) < limit:
            failures.append(failure)
    if not failures:
        return {
            "status": "complete",
            "failed_count": 0,
            "failed_total": 0,
            "failures_truncated": False,
            "sources": [],
            "failures": [],
            "summary": None,
        }
    noun = "source" if total == 1 else "sources"
    truncated = total > len(failures)
    summary = f"partial: {total} {noun} unreadable"
    if truncated:
        summary = f"{summary} (showing {len(failures)} of {total})"
    return {
        "status": "partial",
        "failed_count": len(failures),
        "failed_total": total,
        "failures_truncated": truncated,
        "sources": list(seen),
        "failures": failures,
        "summary": summary,
    }
