# Feature Specification: Read the WAL's own header before reporting its transactions

## Overview

`dfs/modules/forensics/recovery.py:452-461` reads 32 bytes of a `-wal` file and uses
only `header[8:12]`, and even that is second choice: `frame_page_size = page_size or
int.from_bytes(header[8:12], "big")` prefers the main database's page size. The WAL's
magic at bytes 0–4, its format version at 4–8 and each frame's checksum pair are never
checked. Any 32-byte-prefixed file named `<db>-wal` — a stale WAL from another
database, a text file, a torn frame — is therefore parsed as frames and reported as
`wal_transaction_count` / `wal_committed_transaction_count`: transactions the tool
never observed, presented as ones it did.

The complementary case is refused too early. `dfs/modules/forensics/recovery.py:117-119`
returns "Not a SQLite database" with an empty fragment list when the first page's
header is unreadable, *before* `_recovery_sources` is asked for the `-wal` and
`-journal` beside the file — which is exactly the case sidecars exist for, a
hard-stopped or partially overwritten database whose WAL still holds every page. That
early return also has no `summary`, unlike every other return path, so a caller reading
`result["summary"]` fails on the one path that needs the clearest answer.

## Goals

- Report a transaction only when the file it came from said it was a WAL.
- Recover a headerless database through the sidecars that survive it.

## Scope

**In:** `dfs/modules/forensics/recovery.py` — the WAL frame walk, the page-size
resolution, the headerless-database return path and the per-source summary fields; the
CLI sentence in `dfs_headless_cli/forensics.py` that prints the WAL counts; and the
tests that pin them.

**Out:** the WAL transaction grouping added on 2026-10-30, `carving.py`'s source scan,
and SQLite reads through `dfs/core/sqlite_io.py`.

## Acceptance criteria

- [ ] The WAL magic (`0x377f0682` / `0x377f0683`) and format version are validated
      before a frame is read, and a file that fails them yields no transactions and a
      named reason.
- [ ] The page size comes from the WAL's own header when the database header is
      unreadable, and a page size that is not a power of two in [512, 65536] is
      refused by name instead of producing page arithmetic.
- [ ] Each frame's checksum pair is verified against the running checksum; the walk
      stops at the first failure and reports `wal_rejected_frames` and
      `wal_parse_stopped_at_frame`, keeping the frames before it.
- [ ] A database whose page 1 is zeroed is recovered through its `-wal` with
      `header_unreadable: true`, and every return path carries a `summary`.
- [ ] The CLI sentence distinguishes "no transactions" from "the WAL could not be
      read".
