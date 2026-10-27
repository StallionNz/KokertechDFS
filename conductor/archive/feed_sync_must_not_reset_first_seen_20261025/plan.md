# Implementation Plan: Stop resetting an indicator's first_seen on every feed sync

**Track:** feed_sync_must_not_reset_first_seen_20261025
**Source finding:** REPO-3 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Add the two-import test from the `Verify` line and confirm the stored
      `first_seen` moves to the second timestamp.

## Phase 2: Fix

- [x] Replace `INSERT OR REPLACE` with `INSERT ... ON CONFLICT(ioc) DO UPDATE
      SET kind = excluded.kind, source = excluded.source`, leaving
      `first_seen` as stored.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`,
      `ruff format --check` and `ty check`.

## Risks

- Callers that relied on the row being replaced wholesale (for example a
  changed primary key shape) must be checked; the schema is unchanged by this
  fix.

## Phase log (2026-10-26)

Phase 2 was already in the tree when this track was picked up: `add_iocs` writes
`INSERT INTO iocs(ioc, kind, source, first_seen) VALUES (?, ?, ?, ?) ON
CONFLICT(ioc) DO UPDATE SET kind=excluded.kind, source=excluded.source,
first_seen=MIN(iocs.first_seen, excluded.first_seen)`, so a repeated import
keeps the earliest sighting (the `MIN`, not a bare `first_seen=iocs.first_seen`,
so a payload that carries an *earlier* stamp still improves the record) and
`list_iocs`'s `ORDER BY first_seen DESC` is a sighting order again. The only
statement in the module that still uses `INSERT OR REPLACE` is
`_write_feed_state`, which targets `ioc_feed_sync` — feed state, not an
indicator, and replacing it is correct.

Coverage added here: `tests/unit/test_ioc_db.py` already pinned the sighting half
(`test_feed_sync_keeps_the_earliest_first_seen`); it did not pin the other half
of the contract, so `test_a_reimport_refreshes_kind_and_source_but_not_first_seen`
now asserts that one row survives, `kind` and `source` moved to the newest
payload, and `first_seen` did not. Both match `-k first_seen`.

The Phase 1 red state was established by reading the old statement, not by a
run: `INSERT OR REPLACE` deletes the conflicting row and inserts the new one, so
the stored `first_seen` became the argument. The coordinator runs the file.

Phase 3 run 2026-10-26: `pytest tests/unit/test_wallet_lookup.py tests/unit/test_ioc_db.py tests/unit/test_core_http.py tests/unit/test_forensics_sqlite_analyzer.py -q` -> 44 passed, exit 0; `pytest tests/unit tests/gui -q -p no:randomly` -> 1796 collected, 0 failed, 4 skipped, exit 0; `ruff check` clean, `ruff format --check` clean, `ty check` clean on `dfs/`, `dfs_headless_cli/` and `kokertechdfs/`.
