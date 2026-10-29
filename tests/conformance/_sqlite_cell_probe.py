"""Read SQLite b-tree cells at page level, to prove what the evidence holds.

`dfs forensics recover` scans printable runs, so it cannot say whether a deleted
row is *absent* or merely *unreadable to a scanner*. This module answers the
first question for NIST's recovery data set, whose `invoice_items` rows are all
numeric: it decodes real cells, with their record fields, straight out of the
page images the file and its sidecars contain.

It is a test fixture, not a recovery feature: it only knows the format, and it
deliberately ignores overflow chains because the table it is used on has none.
Format facts that are easy to get wrong, and cost a round each:

* On page 1 the b-tree header starts at offset 100, after the file header, but
  **cell offsets remain relative to the start of the page**, not to the header.
* `PERSIST` leaves the `-journal` on disk after a commit and zeroes its 28-byte
  header, so the documented page size and nonce read zero while the page records
  are intact: `4 + page_size + 4` bytes each from the first sector boundary.
* Live cells are read from the cell-pointer array. Cells freed by a `DELETE`
  inside the same image are *not* read: they sit on the page's freeblock list,
  and no table in the recovery data set relies on them.
* `INTEGER PRIMARY KEY` is stored as NULL in the record; the value is the cell's
  rowid.
"""

from __future__ import annotations

import pathlib
import struct
from collections.abc import Iterable

_PAGE_TYPES = (0x02, 0x05, 0x0A, 0x0D)


def _varint(buf: bytes, offset: int) -> tuple[int, int]:
    value = 0
    for index in range(9):
        byte = buf[offset + index]
        if index == 8:
            return (value << 8) | byte, offset + 9
        value = (value << 7) | (byte & 0x7F)
        if not byte & 0x80:
            return value, offset + index + 1
    raise ValueError("varint too long")


def _serial_size(serial: int) -> int:
    if serial in (0, 8, 9):
        return 0
    if 1 <= serial <= 4:
        return serial
    if serial == 5:
        return 6
    if serial in (6, 7):
        return 8
    if serial in (10, 11):
        raise ValueError("reserved serial type")
    return (serial - 12) // 2


def _decode_serial(serial: int, raw: bytes) -> object:
    if serial == 0:
        return None
    if 1 <= serial <= 6:
        return int.from_bytes(raw, "big", signed=True)
    if serial == 7:
        return struct.unpack(">d", raw)[0]
    if serial == 8:
        return 0
    if serial == 9:
        return 1
    if serial % 2 == 0:
        return raw
    return raw.decode("utf-8", errors="replace")


def _decode_record(payload: bytes) -> list[object]:
    header_len, pos = _varint(payload, 0)
    serials: list[int] = []
    while pos < header_len:
        serial, pos = _varint(payload, pos)
        serials.append(serial)
    body = header_len
    values: list[object] = []
    for serial in serials:
        size = _serial_size(serial)
        values.append(_decode_serial(serial, payload[body : body + size]))
        body += size
    return values


def _local_payload(payload_len: int, usable: int) -> int:
    max_local = usable - 35
    if payload_len <= max_local:
        return payload_len
    min_local = ((usable - 12) * 32 // 255) - 23
    candidate = min_local + ((payload_len - min_local) % (usable - 4))
    return candidate if candidate <= max_local else min_local


def _header_offset(page_number: int) -> int:
    return 100 if page_number == 1 else 0


def _leaf_rows(page: bytes, usable: int, *, page_number: int) -> list[tuple[int, list[object]]]:
    start = _header_offset(page_number)
    if page[start] != 0x0D:
        return []
    count = int.from_bytes(page[start + 3 : start + 5], "big")
    rows: list[tuple[int, list[object]]] = []
    for index in range(count):
        pointer = int.from_bytes(page[start + 8 + 2 * index : start + 10 + 2 * index], "big")
        if pointer == 0 or pointer >= len(page):
            continue
        try:
            payload_len, pos = _varint(page, pointer)
            rowid, pos = _varint(page, pos)
            if payload_len > usable:
                continue
            local = _local_payload(payload_len, usable)
            values = _decode_record(page[pos : pos + local])
        except (ValueError, IndexError):
            continue
        rows.append((rowid, values))
    return rows


def _leaves(db: bytes, root: int, usable: int, page_size: int) -> list[int]:
    seen: set[int] = set()
    leaves: list[int] = []
    stack = [root]
    while stack:
        number = stack.pop()
        if number in seen or number < 1:
            continue
        seen.add(number)
        page = db[(number - 1) * page_size : number * page_size]
        if not page:
            continue
        start = _header_offset(number)
        if page[start] == 0x0D:
            leaves.append(number)
        elif page[start] == 0x05:
            count = int.from_bytes(page[start + 3 : start + 5], "big")
            for index in range(count):
                pointer = int.from_bytes(
                    page[start + 12 + 2 * index : start + 14 + 2 * index], "big"
                )
                if pointer + 4 <= len(page):
                    stack.append(int.from_bytes(page[pointer : pointer + 4], "big"))
            stack.append(int.from_bytes(page[start + 8 : start + 12], "big"))
    return leaves


def _master_rows(db: bytes, page_size: int, usable: int) -> list[list[object]]:
    rows: list[list[object]] = []
    for number in _leaves(db, 1, usable, page_size):
        page = db[(number - 1) * page_size : number * page_size]
        rows.extend(values for _rowid, values in _leaf_rows(page, usable, page_number=number))
    return rows


def _journal_pages(journal: bytes, page_size: int) -> list[tuple[int, bytes]]:
    """Page records of a rollback journal, header or not.

    A committed `PERSIST` journal has a zeroed header, so the stride is found by
    whichever candidate reads the most page images as b-tree pages.
    """
    best: list[tuple[int, bytes]] = []
    for stride in (page_size + 8, page_size + 4, page_size):
        for start in (512, 28, 0):
            found: list[tuple[int, bytes]] = []
            offset = start
            while offset + stride <= len(journal):
                number = int.from_bytes(journal[offset : offset + 4], "big")
                image = journal[offset + 4 : offset + 4 + page_size]
                if 1 <= number <= 1_000_000 and image[:1] and image[0] in _PAGE_TYPES:
                    found.append((number, image))
                offset += stride
            if len(found) > len(best):
                best = found
    return best


def rows_present(db_path: pathlib.Path, ids: Iterable[int]) -> dict[str, set[int]]:
    """Return which of *ids* survive as cells, and where.

    ``main-db`` counts live cells in the database file itself; ``journal``
    counts cells in the rollback journal's pre-image pages. A WAL's frames are
    not counted: after a delete they hold the *post-delete* pages, which is why
    the pre-delete rows are in the database file and not in the log.
    """
    wanted = set(ids)
    db = db_path.read_bytes()
    page_size = int.from_bytes(db[16:18], "big")
    page_size = 65536 if page_size == 1 else page_size
    usable = page_size - db[20]
    found: dict[str, set[int]] = {"main-db": set(), "journal": set()}

    master = _master_rows(db, page_size, usable)
    table = next(row for row in master if len(row) >= 4 and row[1] == "invoice_items")
    root = int(str(table[3]))
    for number in _leaves(db, root, usable, page_size):
        page = db[(number - 1) * page_size : number * page_size]
        for rowid, _values in _leaf_rows(page, usable, page_number=number):
            if rowid in wanted:
                found["main-db"].add(rowid)

    journal_path = pathlib.Path(str(db_path) + "-journal")
    if journal_path.exists():
        for number, image in _journal_pages(journal_path.read_bytes(), page_size):
            for rowid, _values in _leaf_rows(image, usable, page_number=number):
                if rowid in wanted:
                    found["journal"].add(rowid)
    return found
