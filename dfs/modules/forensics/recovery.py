from __future__ import annotations

import pathlib
import re
from collections import Counter
from collections.abc import Iterator
from typing import Any

_RE_URL = re.compile(r"https?://[^\s\"'<>]+")
_RE_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_RE_PHONE = re.compile(r"\+?\d[\d -]{7,}\d")
_RE_TEXT_RUN = re.compile(rb"[\x20-\x7e]{6,}")

#: Bytes examined per read while a scan streams its input. A fixed window is what
#: makes the peak memory independent of the evidence size: the previous
#: implementation called ``read_bytes()`` and peaked at exactly the file size,
#: 1:1 (measured: a 256 MiB input, a 256 MiB peak), so a multi-gigabyte image was
#: an allocation rather than a scan.
SCAN_CHUNK_BYTES = 8 * 1024 * 1024

#: Extra bytes carried past a segment boundary so a printable run that straddles
#: it is still read whole. Each run is attributed to the segment it starts in.
SEGMENT_CARRY_BYTES = 64 * 1024


class _InputReader:
    """A bounded, random-access view over a file.

    ``budget`` is how many bytes the scan may examine — not a memory guard. A file
    larger than the budget is scanned up to it and ``truncated`` says so, because a
    partial scan is real evidence and must not read as a complete one.
    """

    def __init__(self, path: pathlib.Path, *, budget: int | None = None) -> None:
        self.path = pathlib.Path(path)
        self.size = self.path.stat().st_size
        self.limit = self.size if budget is None else min(self.size, max(int(budget), 0))
        self._handle: Any = None

    @property
    def truncated(self) -> bool:
        return self.limit < self.size

    def __enter__(self) -> _InputReader:
        return self

    def __exit__(self, *_exc: object) -> bool:
        self.close()
        return False

    def close(self) -> None:
        if self._handle is not None:
            self._handle.close()
            self._handle = None

    def read_at(self, offset: int, length: int) -> bytes:
        if length <= 0 or offset < 0 or offset >= self.limit:
            return b""
        length = min(length, self.limit - offset)
        if self._handle is None:
            self._handle = self.path.open("rb")
        self._handle.seek(offset)
        return self._handle.read(length)

    def segments(
        self, *, chunk: int | None = None, carry: int | None = None
    ) -> Iterator[tuple[int, bytes, int]]:
        """Yield ``(offset, data, own_length)``; beyond ``own_length`` is carry.

        The defaults are resolved per call, so a caller (or a test) can change the
        window without having to re-import the module.
        """
        chunk = SCAN_CHUNK_BYTES if chunk is None else chunk
        carry = SEGMENT_CARRY_BYTES if carry is None else carry
        position = 0
        while position < self.limit:
            own = min(chunk, self.limit - position)
            yield position, self.read_at(position, own + carry), own
            position += own


def _sidecar_paths(db_path: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    """The rollback journal and the write-ahead log SQLite keeps beside a database."""
    return (
        db_path.with_name(db_path.name + "-journal"),
        db_path.with_name(db_path.name + "-wal"),
    )


def _evidence_totals(db_path: pathlib.Path, *, budget: int | None) -> tuple[int, int, bool]:
    """``(size_bytes, scanned_bytes, truncated)`` over every file the scan opens.

    The sidecars are evidence: on a hard-stopped database they can hold every
    byte the scan recovers, while the database file itself is one page. Counting
    only the database made ``scanned_bytes`` understate what had been read — 4,096
    bytes reported where the ``-wal`` had supplied every value — so the totals are
    the sum over the files, and *truncated* is true when **any** of them was cut at
    the budget rather than only the database.
    """
    size_bytes = 0
    scanned_bytes = 0
    truncated = False
    for path in (db_path, *_sidecar_paths(db_path)):
        if not path.exists():
            continue
        reader = _InputReader(path, budget=budget)
        size_bytes += reader.size
        scanned_bytes += reader.limit
        truncated = truncated or reader.truncated
    return size_bytes, scanned_bytes, truncated


def recover_deleted_records(
    db_path: pathlib.Path, *, max_fragments: int = 500, max_bytes: int | None = None
) -> dict[str, Any]:
    with _InputReader(db_path, budget=max_bytes) as reader:
        page_size = _sqlite_page_size(reader.read_at(0, 100))
        if page_size <= 0:
            return {"path": str(db_path), "error": "Not a SQLite database", "fragments": []}
        sources = _recovery_sources(reader, db_path, page_size=page_size, budget=max_bytes)
        fragments: list[dict[str, Any]] = []
        for source in sources:
            # One fragment past the cap is the probe that makes "more remain" an
            # observation rather than an inference: a source holding exactly
            # `max_fragments` fragments cannot show whether the scan finished, and
            # equality with the cap is not evidence that it stopped there.
            fragments.extend(_fragments_from_source(source, limit=max_fragments + 1))
            if len(fragments) > max_fragments:
                break
        unique = _dedupe_fragments(fragments)[:max_fragments]
        # The scan stopped because of the cap, not because the evidence ended.
        # `truncated` below describes the byte budget only: the two limits answer
        # different questions and neither may stand for the other.
        cap_reached = len(fragments) > max_fragments
        source_counts = Counter(
            str(fragment.get("source_kind") or "unknown") for fragment in unique
        )
        page_analysis = {
            "page_size": page_size,
            "total_pages": reader.limit // page_size if page_size else 0,
            "freelist_pages": [
                entry["page_number"]
                for entry in sources
                if entry.get("source_kind") == "freelist-page"
            ],
            "overflow_pages": [
                entry["page_number"]
                for entry in sources
                if entry.get("source_kind") == "overflow-page"
            ],
            "rollback_journal_present": any(
                entry.get("source_kind") == "rollback-journal" for entry in sources
            ),
            "wal_present": any(entry.get("source_kind") == "wal-frame" for entry in sources),
        }
        size_bytes, scanned_bytes, truncated = _evidence_totals(db_path, budget=max_bytes)
        wal_transactions = _wal_transactions(
            [source for source in sources if source.get("source_kind") == "wal-frame"],
            page_size=page_size,
        )
        summary = {
            "fragment_count": len(unique),
            "max_fragments": max_fragments,
            "fragment_cap_reached": cap_reached,
            "page_size": page_size,
            "high_confidence_count": sum(
                1 for fragment in unique if fragment.get("confidence") == "high"
            ),
            "source_counts": dict(sorted(source_counts.items())),
            "wal_transaction_count": len(wal_transactions),
            "wal_committed_transaction_count": sum(
                1 for transaction in wal_transactions if transaction["committed"]
            ),
            "size_bytes": size_bytes,
            "scanned_bytes": scanned_bytes,
            "truncated": truncated,
            "budget_bytes": max_bytes,
        }
    return {
        "path": str(db_path),
        "summary": summary,
        "page_analysis": page_analysis,
        "wal_transactions": wal_transactions,
        "sources": [_public_source(source) for source in sources],
        "fragments": unique,
    }


def _public_source(source: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in source.items() if key not in {"blob", "path"}}


def _recovery_sources(
    reader: _InputReader,
    db_path: pathlib.Path,
    *,
    page_size: int,
    budget: int | None = None,
) -> list[dict[str, Any]]:
    """Describe what to scan, including the journal and WAL beside the database.

    *budget* is the same scan budget the main file got, so a side file is read
    whole when the scan is unbudgeted and is cut at the same number when it is
    not.
    """
    sources: list[dict[str, Any]] = [
        {
            "source_kind": "main-db",
            "origin": str(db_path),
            "offset": 0,
            "path": reader.path,
            "length": reader.limit,
            "truncated": reader.truncated,
        },
    ]
    for page_number in _freelist_pages(reader, page_size=page_size):
        page = reader.read_at((page_number - 1) * page_size, page_size)
        if page:
            sources.append(
                {
                    "source_kind": "freelist-page",
                    "origin": str(db_path),
                    "page_number": page_number,
                    "offset": (page_number - 1) * page_size,
                    "blob": page,
                }
            )
    for page_number in _overflow_candidates(reader, page_size=page_size):
        page = reader.read_at((page_number - 1) * page_size, page_size)
        if page:
            sources.append(
                {
                    "source_kind": "overflow-page",
                    "origin": str(db_path),
                    "page_number": page_number,
                    "offset": (page_number - 1) * page_size,
                    "blob": page,
                }
            )
    journal_path, wal_path = _sidecar_paths(db_path)
    if journal_path.exists():
        with _InputReader(journal_path, budget=budget) as journal:
            sources.append(
                {
                    "source_kind": "rollback-journal",
                    "origin": str(journal_path),
                    "offset": 0,
                    "path": journal.path,
                    "length": journal.limit,
                    "truncated": journal.truncated,
                }
            )
    if wal_path.exists():
        with _InputReader(wal_path, budget=budget) as wal:
            sources.extend(_wal_frames(wal, page_size=page_size, origin=str(wal_path)))
    return sources


def _fragments_from_source(source: dict[str, Any], *, limit: int) -> list[dict[str, Any]]:
    path = source.get("path")
    if path is None:
        blob = bytes(source.get("blob") or b"")
        return _fragments_from_segments(source, [(0, blob, len(blob))], limit=limit)
    reader = _InputReader(path, budget=int(source.get("length") or 0))
    try:
        return _fragments_from_segments(source, reader.segments(), limit=limit)
    finally:
        reader.close()


def _fragments_from_segments(
    source: dict[str, Any],
    segments: Iterator[tuple[int, bytes, int]] | list[tuple[int, bytes, int]],
    *,
    limit: int,
) -> list[dict[str, Any]]:
    base_offset = int(source.get("offset") or 0)
    out: list[dict[str, Any]] = []
    for segment_start, data, own in segments:
        for match in _RE_TEXT_RUN.finditer(data):
            if match.start() >= own:
                break
            text = match.group(0).decode("utf-8", errors="ignore")
            for fragment_text, relative_offset in _extract_interesting_fragments(text):
                out.append(
                    {
                        "text": fragment_text,
                        "offset": base_offset + segment_start + match.start() + relative_offset,
                        "page_number": source.get("page_number"),
                        "source_kind": source.get("source_kind"),
                        "origin": source.get("origin"),
                        "confidence": _confidence(
                            fragment_text,
                            source_kind=str(source.get("source_kind") or "main-db"),
                        ),
                    }
                )
                if len(out) >= limit:
                    return out
    return out


def _dedupe_fragments(fragments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, str, int | None]] = set()
    out: list[dict[str, Any]] = []
    for fragment in fragments:
        key = (
            str(fragment.get("text") or ""),
            str(fragment.get("source_kind") or ""),
            fragment.get("page_number"),
        )
        if key in seen:
            continue
        seen.add(key)
        out.append(fragment)
    return out


def _interesting(text: str) -> bool:
    lowered = text.lower()
    return any(
        token in lowered for token in ("http", "@", "session", "chat", "token", "login", "message")
    )


def _extract_interesting_fragments(text: str) -> list[tuple[str, int]]:
    out: list[tuple[str, int]] = []
    for regex in (_RE_URL, _RE_EMAIL, _RE_PHONE):
        for match in regex.finditer(text):
            out.append((match.group(0), match.start()))
    if out:
        return out
    return [(text, 0)] if _interesting(text) else []


def _confidence(text: str, *, source_kind: str) -> str:
    lowered = text.lower()
    if any(token in lowered for token in ("http://", "https://", "@", "token", "password")):
        return "high" if source_kind != "main-db" else "medium"
    if any(token in lowered for token in ("chat", "message", "login", "session")):
        return "medium"
    return "low"


def _sqlite_page_size(db: bytes) -> int:
    if len(db) < 100 or not db.startswith(b"SQLite format 3\x00"):
        return 0
    ps = int.from_bytes(db[16:18], "big")
    return 65536 if ps == 1 else ps


def _freelist_pages(reader: _InputReader, *, page_size: int) -> list[int]:
    if page_size <= 0 or reader.limit < 40:
        return []
    first_trunk = int.from_bytes(reader.read_at(32, 4), "big")
    total_pages = reader.limit // page_size
    seen: set[int] = set()
    out: list[int] = []
    page = first_trunk
    while 0 < page <= total_pages and page not in seen:
        seen.add(page)
        out.append(page)
        trunk = reader.read_at((page - 1) * page_size, page_size)
        next_trunk = int.from_bytes(trunk[0:4], "big") if len(trunk) >= 4 else 0
        leaf_count = int.from_bytes(trunk[4:8], "big") if len(trunk) >= 8 else 0
        for index in range(min(leaf_count, max((len(trunk) - 8) // 4, 0))):
            pointer = int.from_bytes(trunk[8 + (index * 4) : 12 + (index * 4)], "big")
            if 0 < pointer <= total_pages:
                out.append(pointer)
        page = next_trunk
    return sorted(set(out))


def _iter_pages(
    reader: _InputReader, *, page_size: int, start_page: int = 2
) -> Iterator[tuple[int, bytes]]:
    """Walk whole pages in read-sized blocks, so a page count costs seeks, not syscalls."""
    if page_size <= 0:
        return
    total_pages = reader.limit // page_size
    step = max(1, SCAN_CHUNK_BYTES // page_size)
    page = start_page
    while page <= total_pages:
        count = min(step, total_pages - page + 1)
        block = reader.read_at((page - 1) * page_size, count * page_size)
        if not block:
            return
        for index in range(0, len(block), page_size):
            chunk = block[index : index + page_size]
            if len(chunk) < page_size:
                return
            yield page, chunk
            page += 1


def _overflow_candidates(reader: _InputReader, *, page_size: int) -> list[int]:
    if page_size <= 0:
        return []
    known = set(_freelist_pages(reader, page_size=page_size))
    total_pages = reader.limit // page_size
    out: list[int] = []
    for page_number, page in _iter_pages(reader, page_size=page_size):
        if page_number in known:
            continue
        page_type = page[0]
        next_page = int.from_bytes(page[:4], "big")
        ascii_hits = len(_RE_TEXT_RUN.findall(page))
        if (
            page_type not in {0x02, 0x05, 0x0A, 0x0D}
            and 0 < next_page <= total_pages
            and ascii_hits
        ):
            out.append(page_number)
    return out


def _wal_transactions(frames: list[dict[str, Any]], *, page_size: int) -> list[dict[str, Any]]:
    """Group WAL frames into the transactions CFTT's AO-08 asks to be sequenced.

    A transaction is the run of frames ending at a commit frame; frames after the
    last commit belong to a transaction that never committed, and are reported as
    a final group with ``committed: false`` rather than folded into its
    predecessor. ``committed`` is therefore an observation about the evidence, not
    an assumption that the log ended cleanly.
    """
    transactions: list[dict[str, Any]] = []
    start = 0
    while start < len(frames):
        end = start
        while not frames[end].get("commit") and end + 1 < len(frames):
            end += 1
        group = frames[start : end + 1]
        committed = bool(group[-1].get("commit"))
        transactions.append(
            {
                "index": len(transactions),
                "first_frame": int(group[0].get("frame_index") or 0),
                "last_frame": int(group[-1].get("frame_index") or 0),
                "frame_count": len(group),
                "first_page": group[0].get("page_number"),
                "last_page": group[-1].get("page_number"),
                "start_offset": int(group[0].get("offset") or 0),
                "end_offset": int(group[-1].get("offset") or 0) + page_size,
                "db_pages_after_commit": int(group[-1].get("db_pages_after_commit") or 0),
                "committed": committed,
            }
        )
        start = end + 1
    return transactions


def _wal_frames(reader: _InputReader, *, page_size: int, origin: str) -> list[dict[str, Any]]:
    if reader.limit < 32:
        return []
    header = reader.read_at(0, 32)
    frame_page_size = page_size or int.from_bytes(header[8:12], "big")
    if frame_page_size <= 0:
        return []
    out: list[dict[str, Any]] = []
    offset = 32
    frame_index = 0
    while offset + 24 + frame_page_size <= reader.limit:
        frame_header = reader.read_at(offset, 24)
        data_start = offset + 24
        # Bytes 4-8 of the frame header are the database size in pages *after* the
        # commit this frame completes, and are zero for a frame in the middle of a
        # transaction. That byte is the only commit marker a WAL carries: the
        # frames have no timestamps, which is why a WAL timeline cannot be built.
        db_pages_after_commit = int.from_bytes(frame_header[4:8], "big")
        out.append(
            {
                "source_kind": "wal-frame",
                "origin": origin,
                "page_number": int.from_bytes(frame_header[0:4], "big"),
                "frame_index": frame_index,
                "offset": data_start,
                "db_pages_after_commit": db_pages_after_commit,
                "commit": db_pages_after_commit > 0,
                "blob": reader.read_at(data_start, frame_page_size),
            }
        )
        offset = data_start + frame_page_size
        frame_index += 1
    return out
