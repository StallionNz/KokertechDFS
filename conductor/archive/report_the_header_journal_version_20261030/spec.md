# Feature Specification: Report the SQLite header's journal version, not the opened copy's

## Overview

`dfs/modules/forensics/sqlite_analyzer.py` builds its `pragma` block from
`PRAGMA` statements run on a private, read-only copy of the database. For a WAL
database that was closed cleanly — the state an app leaves, and the state a
CFTT test action leaves after `.quit`, because SQLite checkpoints and removes the
`-wal` — that copy opens in rollback mode, so `PRAGMA journal_mode` answers
`delete` while bytes 18 and 19 of the file header still say `2` (WAL). The
payload therefore reports the mode of the connection it opened as though it were
the file's format, and it reports neither header byte at all.

NIST CFTT Federated Testing, SQLite module, SFT-01 (CA-04, CA-05) asks for the
journal mode of each test action; the CFTT self-run in
`docs/CONFORMANCE_CFTT_sqlite_recovery_20261030.md` records the case as partially
met because of this. The same run's gap **G-1** is this specification.

## Goals

- Read the file format write version and read version from the 100-byte header
  and report them, so a WAL file is identifiable as one without its `-wal`.
- Give `journal_mode` a stated source, so the connection's answer is never read
  as the file's answer.

## Scope

**In:** the `pragma` block of `SqliteAnalysis`, the `dfs forensics sqlite`
console line that prints the same fact, and the manual's SQLite section.

**Out:** distinguishing `delete` / `truncate` / `persist` / `off` from each
other. All four write header version `1`, so a closed database cannot carry the
word; the report says so and the tool must not invent one.

**Out:** changing the meaning of the existing `pragma.journal_mode` key, which
consumers and existing tests read. It keeps the connection's value and gains a
source marker.

## Acceptance criteria

- [ ] `pragma` carries `write_version` and `read_version` read from header bytes
      18 and 19, `header_journal_mode` (`wal` / `rollback`) derived from them,
      and `journal_mode_source: "connection"` beside the unchanged
      `journal_mode`.
- [ ] A WAL database with no `-wal` beside it reports
      `journal_mode: "delete"`, `header_journal_mode: "wal"`,
      `write_version: 2`, `read_version: 2`.
- [ ] A rollback-journal database reports `header_journal_mode: "rollback"` and
      versions of `1`, whatever mode it was last set to.
- [ ] A file too short to have a header, or not a SQLite file, reports the three
      header fields as `null` rather than guessing.
- [ ] `dfs forensics sqlite` prints one line when the connection's mode and the
      header's disagree, naming both.
- [ ] Reading the header does not open the file for writing; the evidence bytes
      and its sidecars are unchanged (the existing tests for that still pass).
