from __future__ import annotations

import pathlib
from typing import Any, TypedDict

from dfs.modules.forensics.recovery import (
    SCAN_CHUNK_BYTES,
    _InputReader,
    _recovery_sources,
    _sqlite_page_size,
)

#: Bytes copied per write while a carved region is streamed to its file.
COPY_CHUNK_BYTES = 1024 * 1024


class _CarveSignature(TypedDict):
    kind: str
    header: bytes
    footer: bytes
    extension: str
    max_size: int


_SIGNATURES: list[_CarveSignature] = [
    {
        "kind": "jpg",
        "header": b"\xff\xd8\xff",
        "footer": b"\xff\xd9",
        "extension": ".jpg",
        "max_size": 25 * 1024 * 1024,
    },
    {
        "kind": "png",
        "header": b"\x89PNG\r\n\x1a\n",
        "footer": b"IEND\xaeB`\x82",
        "extension": ".png",
        "max_size": 25 * 1024 * 1024,
    },
    {
        "kind": "pdf",
        "header": b"%PDF-",
        "footer": b"%%EOF",
        "extension": ".pdf",
        "max_size": 50 * 1024 * 1024,
    },
    {
        "kind": "zip",
        "header": b"PK\x03\x04",
        "footer": b"PK\x05\x06",
        "extension": ".zip",
        "max_size": 50 * 1024 * 1024,
    },
]


def carve_deleted_files(
    input_path: pathlib.Path,
    output_dir: pathlib.Path,
    *,
    source: str = "auto",
    max_matches: int = 50,
    max_bytes: int | None = None,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    with _InputReader(input_path, budget=max_bytes) as reader:
        scan_sources = _scan_sources(
            reader, input_path, source=source, budget=max_bytes
        )
        carved: list[dict[str, Any]] = []
        counter = 0
        for source_entry in scan_sources:
            batch, counter = _carve_from_source(
                source_entry,
                output_dir=output_dir,
                max_matches=max_matches - len(carved),
                counter=counter,
            )
            carved.extend(batch)
            if len(carved) >= max_matches:
                break
        scanned_bytes = reader.limit
        size_bytes = reader.size
        truncated = reader.truncated
    return {
        "input": str(input_path),
        "source": source,
        "output_dir": str(output_dir),
        "carved_count": len(carved),
        "size_bytes": size_bytes,
        "scanned_bytes": scanned_bytes,
        "truncated": truncated,
        "budget_bytes": max_bytes,
        "sources": [
            {key: value for key, value in item.items() if key not in {"blob", "path"}}
            for item in scan_sources
        ],
        "carved": carved,
    }


def _scan_sources(
    reader: _InputReader,
    input_path: pathlib.Path,
    *,
    source: str,
    budget: int | None = None,
) -> list[dict[str, Any]]:
    if source != "image":
        page_size = _sqlite_page_size(reader.read_at(0, 100))
        if source == "sqlite" or page_size > 0:
            return _recovery_sources(
                reader, input_path, page_size=page_size, budget=budget
            )
    return [
        {
            "source_kind": "raw-image",
            "origin": str(input_path),
            "offset": 0,
            "path": reader.path,
            "length": reader.limit,
            "truncated": reader.truncated,
        }
    ]


def _carve_from_source(
    source_entry: dict[str, Any], *, output_dir: pathlib.Path, max_matches: int, counter: int
) -> tuple[list[dict[str, Any]], int]:
    if max_matches <= 0:
        return [], counter
    path = source_entry.get("path")
    if path is None:
        return _carve_from_blob(
            source_entry, output_dir=output_dir, max_matches=max_matches, counter=counter
        )
    reader = _InputReader(path, budget=int(source_entry.get("length") or 0))
    try:
        return _carve_from_reader(
            source_entry,
            reader,
            output_dir=output_dir,
            max_matches=max_matches,
            counter=counter,
        )
    finally:
        reader.close()


def _carve_from_reader(
    source_entry: dict[str, Any],
    reader: _InputReader,
    *,
    output_dir: pathlib.Path,
    max_matches: int,
    counter: int,
) -> tuple[list[dict[str, Any]], int]:
    """Carve by streaming: each signature is searched window by window.

    Nothing scales with the image: the search reads one window at a time, and a
    matched region is copied to its file in ``COPY_CHUNK_BYTES`` blocks, so the
    largest allocation is a window rather than the file.
    """
    out: list[dict[str, Any]] = []
    base_offset = int(source_entry.get("offset") or 0)
    for signature in _SIGNATURES:
        position = 0
        while len(out) < max_matches:
            start = _find(reader, signature["header"], position, reader.limit)
            if start < 0:
                break
            header_end = start + len(signature["header"])
            footer = _find(
                reader,
                signature["footer"],
                header_end,
                min(start + int(signature["max_size"]), reader.limit),
            )
            if footer < 0:
                position = header_end
                continue
            end = min(footer + len(signature["footer"]), start + int(signature["max_size"]))
            file_name = f"carved_{counter:03d}_{signature['kind']}{signature['extension']}"
            path = output_dir / file_name
            written = _copy_region(reader, start, end, path)
            out.append(
                {
                    "kind": signature["kind"],
                    "path": str(path),
                    "size_bytes": written,
                    "source_kind": source_entry.get("source_kind"),
                    "origin": source_entry.get("origin"),
                    "offset": base_offset + start,
                    "page_number": source_entry.get("page_number"),
                }
            )
            position = end
            counter += 1
    return out, counter


def _find(reader: _InputReader, needle: bytes, start: int, stop: int) -> int:
    """Absolute offset of *needle* in ``[start, stop)``, or ``-1``.

    Read windows overlap by ``len(needle) - 1`` bytes so a match that straddles a
    window boundary is still found.
    """
    overlap = len(needle) - 1
    position = max(start, 0)
    while position < stop:
        length = min(SCAN_CHUNK_BYTES + overlap, stop - position)
        window = reader.read_at(position, length)
        if not window:
            return -1
        index = window.find(needle)
        if index >= 0:
            return position + index
        if length < SCAN_CHUNK_BYTES + overlap:
            return -1
        position += SCAN_CHUNK_BYTES
    return -1


def _copy_region(reader: _InputReader, start: int, end: int, path: pathlib.Path) -> int:
    written = 0
    with path.open("wb") as handle:
        position = start
        while position < end:
            block = reader.read_at(position, min(COPY_CHUNK_BYTES, end - position))
            if not block:
                break
            handle.write(block)
            written += len(block)
            position += len(block)
    return written


def _carve_from_blob(
    source_entry: dict[str, Any], *, output_dir: pathlib.Path, max_matches: int, counter: int
) -> tuple[list[dict[str, Any]], int]:
    blob = bytes(source_entry.get("blob") or b"")
    if max_matches <= 0:
        return [], counter
    out: list[dict[str, Any]] = []
    for signature in _SIGNATURES:
        start = 0
        while len(out) < max_matches:
            index = blob.find(signature["header"], start)
            if index < 0:
                break
            end_index = blob.find(signature["footer"], index + len(signature["header"]))
            if end_index < 0:
                start = index + len(signature["header"])
                continue
            end = min(end_index + len(signature["footer"]), index + int(signature["max_size"]))
            carved_bytes = blob[index:end]
            file_name = f"carved_{counter:03d}_{signature['kind']}{signature['extension']}"
            path = output_dir / file_name
            path.write_bytes(carved_bytes)
            out.append(
                {
                    "kind": signature["kind"],
                    "path": str(path),
                    "size_bytes": len(carved_bytes),
                    "source_kind": source_entry.get("source_kind"),
                    "origin": source_entry.get("origin"),
                    "offset": int(source_entry.get("offset") or 0) + index,
                    "page_number": source_entry.get("page_number"),
                }
            )
            start = end
            counter += 1
    return out, counter
