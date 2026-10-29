# Implementation Plan: The WAL transaction sequence must be reported

**Track:** the_wal_transaction_sequence_must_be_reported_20261030
**Source finding:** SFT-08 (AO-08) in
`docs/CONFORMANCE_CFTT_sqlite_recovery_20261030.md`, whose §3 recorded the case
as partially met because only the frame order was reported.

## Phase 1: Tests first

- [x] `tests/unit/test_forensics_recovery.py`:
      `test_the_wal_transactions_are_reported_with_their_frame_ranges` builds a
      seven-frame WAL holding two committed transactions and an uncommitted
      tail, and requires the per-frame commit fields, the three ranges, the byte
      offsets and the two summary counts. Fails before the change with
      `KeyError: 'wal_transactions'`.
- [x] The same file: `test_a_database_without_a_wal_reports_no_transactions`
      requires `wal_transactions == []` and zero counts, so absence is reported
      rather than left to a `KeyError`.
- [x] `tests/unit/test_forensics_cli_commands.py`:
      `test_recover_reports_the_wal_transaction_sequence` requires the one-line
      console output (`WAL: 3 transactions (2 committed)`, the frame spans, and
      `frame 4 never committed`); `test_recover_says_nothing_about_a_wal_that_is_not_there`
      pins the silent side. Fails before the change with `StopIteration`.
- [x] `tests/conformance/test_cftt_sqlite_recovery.py`: the known-gap test
      `test_sft08_wal_frames_are_sequenced_but_not_as_transactions` (which
      asserted that no key contained "commit") is replaced by
      `test_sft08_the_wal_transaction_sequence_is_reported`, which requires the
      ranges to tile the log, each commit marker to be exactly the last frame of
      a committed transaction, the fixture's three commits, and no timestamp in
      any transaction.

## Phase 2: Implement

- [x] `_wal_frames` reads the whole 24-byte frame header and records `commit`
      and `db_pages_after_commit` from bytes 4–8.
- [x] `_wal_transactions` groups frames on the commit marker; a tail with none
      becomes one group with `committed: false`.
- [x] The payload carries `wal_transactions`; the summary carries
      `wal_transaction_count` and `wal_committed_transaction_count`.

## Phase 3: Surfaces

- [x] `_describe_wal_sequence` + `_frame_span` in `dfs_headless_cli/forensics.py`
      print the sequence, capped at five spans, and print nothing without a WAL;
      `recover_cmd` records both counts in the case's artifact metadata.

## Phase 4: Verify

- [x] `pytest tests/conformance tests/unit/test_forensics_recovery.py
      tests/unit/test_forensics_cli_commands.py -q` — 71 passed, exit 0.
- [x] The command by hand on NIST's `sft-03-WAL_android.sqlite` prints
      `WAL: 1 transaction (1 committed): frames 0-15`, and the payload reports
      one transaction ending at database size 43 pages over bytes 56–65,952.
- [x] The generated SFT-03 WAL action reports three transactions — frames 0–1,
      2–114 and 115–120, committing 2, 113 and 114 pages.
- [x] `ruff check`, `ruff format --check` and `ty check` on the changed modules —
      clean.

## Risks

- The grouping trusts bytes 4–8 as the commit marker. That is the field SQLite
  writes at commit and zeroes otherwise; a WAL whose header checksum does not
  match will still be grouped, because the engine does not verify salts or
  checksums (AO-08 does not ask it to). A corrupt log can therefore produce a
  wrong sequence, and the payload does not claim the log verified.
- An uncommitted tail is reported, not recovered as committed work. That is the
  correct reading — no commit marker means no commit — but a reader who wants
  every frame's pages must use `sources`, not `wal_transactions`.
- The console line lists at most five committed spans; the payload has them all.
