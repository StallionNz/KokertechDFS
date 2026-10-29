# Feature Specification: The WAL transaction sequence must be reported

## Overview

`dfs/modules/forensics/recovery.py` lists every `-wal` frame it reads, each with
`frame_index`, page number and data offset, in file order. CFTT SFT-08 (AO-08)
asks a tool for "the sequence of transactions", which that list is not: the
frames of one commit are indistinguishable from the next unless the reader knows
that bytes 4–8 of a frame header carry the database size in pages *after* the
commit, and that zero there means the frame does not end a transaction.

`docs/CONFORMANCE_CFTT_sqlite_recovery_20261030.md` records SFT-08 as partially
met for exactly that reason: the sequence was not reported, so the only half of
the case the tool could meet was the frame order it already printed.

## Goals

- Report each WAL transaction with its frame range, byte range, page range and
  the database size it committed, in file order.
- Report a trailing group of frames with no commit marker as uncommitted, rather
  than attaching it to the previous transaction.
- Show the sequence on the command line, and record its counts in a case's
  artifact metadata.

## Scope

**In:** the per-frame `commit` / `db_pages_after_commit` fields of a WAL source,
a top-level `wal_transactions` list and two summary counts, the
`dfs forensics recover` console line and its case metadata, and the SFT-08
verdict text in the report.

**Out:** timelining. A WAL frame header carries a page number, the database size,
two salts and two checksums — no time, and SQLite records none. The verdict stays
partially met, and no external timestamp is invented to fill the gap.

**Out:** WAL salts and checksums, which AO-08 does not ask for and whose absence
from the payload is unrelated to sequencing.

## Acceptance criteria

- [x] Each WAL source carries `commit` and `db_pages_after_commit`, read from
      bytes 4–8 of the frame header.
- [x] `wal_transactions` groups the frames in order, with no frame in two groups,
      a transaction per commit marker, and the frame ranges tiling the log.
- [x] A tail with no commit marker is reported as one uncommitted transaction.
- [x] The summary carries `wal_transaction_count` and
      `wal_committed_transaction_count`; both are zero, not absent, without a WAL.
- [x] `dfs forensics recover` prints the sequence in one line, and stays silent
      when there is no `-wal`.
- [x] The report states the sequencing half as met and the timelining half as not
      available, with the fixture's and NIST's own transaction counts.
