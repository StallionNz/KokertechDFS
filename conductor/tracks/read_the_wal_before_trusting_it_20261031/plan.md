# Implementation Plan: Read the WAL's own header before reporting its transactions

**Track:** read_the_wal_before_trusting_it_20261031
**Source finding:** F-2 and F-3 in SCAN_REPORT_Dfs_20261031.md

## Phase 1: Prove the reader trusts anything named `-wal`

- [x] Task: Write a fixture `-wal` that is 32 bytes of plausible header followed by
      frame-shaped noise (no valid magic), run `recover_deleted_records` over the
      database beside it, and assert no transaction is reported and the refusal is
      named. It must fail today with invented `wal_transaction_count`.
      `test_a_file_named_wal_without_the_magic_reports_no_transactions`, red first
      (KeyError on `wal_status`).
- [x] Task: Write a fixture whose page 1 is zeroed and whose `-wal` holds every page;
      assert fragments are recovered and `summary["header_unreadable"]` is true. It
      must fail today at the "Not a SQLite database" return
      (`dfs/modules/forensics/recovery.py:117-119`).
      `test_a_headerless_database_is_recovered_through_its_wal`, red first.

## Phase 2: Validate the WAL header

- [x] Task: Check the magic at bytes 0–4 and the version at 4–8 in `_wal_frames`
      (`dfs/modules/forensics/recovery.py:452-461`); a file that fails either yields no
      frames and a named reason. Both magic values are accepted, since the low bit
      selects the checksum word order; `test_a_wal_whose_checksums_use_the_big_endian_magic_is_read`
      and `test_a_wal_with_the_wrong_format_version_is_refused` pin the two.
      The header checksum is validated here too — the frame walk starts from its pair.
- [x] Task: Take the page size from the WAL's own field when the database header is
      unreadable, and reject a page size outside the powers of two in [512, 65536] by
      name. The WAL's field now always governs the frame layout, because it is what
      the writer laid the frames out with; the database's page size is only a
      fallback for `page_analysis` when no WAL survives.
      `test_a_wal_page_size_that_is_not_a_power_of_two_is_refused`.
- [x] Task: Verify each frame's checksum pair against the running checksum, stop the
      walk at the first mismatch, and report `wal_rejected_frames` plus
      `wal_parse_stopped_at_frame` while keeping the frames before it.
      `test_a_torn_frame_stops_the_walk_and_keeps_the_transactions_before_it`
      (`partial`, stopped at frame 2, two frames unread, one committed transaction kept).

## Phase 3: Recover a headerless database through its sidecars

- [x] Task: Move the unreadable-header decision after `_recovery_sources`, report
      `header_unreadable: true`, and give that path the same `summary` shape as every
      other return. `test_a_readable_database_does_not_claim_an_unreadable_header`
      compares the two summary key sets.
- [x] Task: Make the CLI sentence in `dfs_headless_cli/forensics.py` distinguish "no
      transactions" from "the WAL could not be read", and re-run the CFTT SQLite
      conformance cases to confirm the verdicts did not move.
      `test_recover_names_a_wal_it_could_not_read`,
      `test_recover_keeps_the_transactions_before_a_torn_frame`; the TUI's one-line
      answer was making the same claim, so it is covered by
      `test_the_tui_names_a_wal_it_could_not_read` and
      `test_the_tui_does_not_call_a_headerless_recovery_complete`.

## Phase 4: Verify

- [x] Task: Run `./.venv/Scripts/python.exe -m pytest tests/unit/test_forensics_recovery.py
      tests/conformance/test_cftt_sqlite_recovery.py -q` — green, including the two new
      fixtures. Also the CLI, carving and TUI call sites: 6 files, 100 passed. The
      conformance cases run against WALs SQLite itself wrote, which is what caught the
      checksum transcription being wrong (a per-word loop where SQLite advances two
      words per round).
- [x] Task: Run `ruff check`, `ruff format --check` and `ty check` — exit 0 each.
- [ ] Task: Conductor - User Manual Verification 'Recover a headerless database through
      its sidecars' (Protocol in workflow.md)

## Risks

- A real WAL written by SQLite uses both magic values depending on the checksum byte
  order; accepting only one would reject valid evidence, so both must be handled and
  each covered by a fixture.
- The frame walk stops at the first checksum failure, so a torn tail must not discard
  the committed transactions before it — the payload's counts and the CFTT verdicts
  both depend on keeping them.
- The 2026-10-30 transaction grouping is recent; the fixtures must assert it still
  groups frames into the same ranges after validation is added.
