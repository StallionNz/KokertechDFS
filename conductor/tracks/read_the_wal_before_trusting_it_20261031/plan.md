# Implementation Plan: Read the WAL's own header before reporting its transactions

**Track:** read_the_wal_before_trusting_it_20261031
**Source finding:** F-2 and F-3 in SCAN_REPORT_Dfs_20261031.md

## Phase 1: Prove the reader trusts anything named `-wal`

- [ ] Task: Write a fixture `-wal` that is 32 bytes of plausible header followed by
      frame-shaped noise (no valid magic), run `recover_deleted_records` over the
      database beside it, and assert no transaction is reported and the refusal is
      named. It must fail today with invented `wal_transaction_count`.
- [ ] Task: Write a fixture whose page 1 is zeroed and whose `-wal` holds every page;
      assert fragments are recovered and `summary["header_unreadable"]` is true. It
      must fail today at the "Not a SQLite database" return
      (`dfs/modules/forensics/recovery.py:117-119`).

## Phase 2: Validate the WAL header

- [ ] Task: Check the magic at bytes 0–4 and the version at 4–8 in `_wal_frames`
      (`dfs/modules/forensics/recovery.py:452-461`); a file that fails either yields no
      frames and a named reason.
- [ ] Task: Take the page size from the WAL's own field when the database header is
      unreadable, and reject a page size outside the powers of two in [512, 65536] by
      name.
- [ ] Task: Verify each frame's checksum pair against the running checksum, stop the
      walk at the first mismatch, and report `wal_rejected_frames` plus
      `wal_parse_stopped_at_frame` while keeping the frames before it.

## Phase 3: Recover a headerless database through its sidecars

- [ ] Task: Move the unreadable-header decision after `_recovery_sources`, report
      `header_unreadable: true`, and give that path the same `summary` shape as every
      other return.
- [ ] Task: Make the CLI sentence in `dfs_headless_cli/forensics.py` distinguish "no
      transactions" from "the WAL could not be read", and re-run the CFTT SQLite
      conformance cases to confirm the verdicts did not move.

## Phase 4: Verify

- [ ] Task: Run `./.venv/Scripts/python.exe -m pytest tests/unit/test_forensics_recovery.py
      tests/conformance/test_cftt_sqlite_recovery.py -q` — green, including the two new
      fixtures.
- [ ] Task: Run `ruff check`, `ruff format --check` and `ty check`.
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
