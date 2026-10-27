# Feature Specification: Make the SQLite deep check opt-in

## Overview

`analyze_sqlite` runs `SELECT COUNT(*) FROM {table}` for every table at `dfs/modules/forensics/sqlite_analyzer.py:82` — SQLite has no cheaper exact count, so each one scans its table, up to `max_tables=200` — and runs `PRAGMA integrity_check` at line 138, which reads the whole database file to check every page. On a 4 GB `msgstore.db` or a 2 GB browser history that turns routine analysis into minutes of full-database reads with no progress output, which reads as a hang, and the row counts it buys are only displayed. The cost is unmeasured — this audit took no timings.

## Goals

- The default analysis returns table names, columns and structure without a full-database read.
- `PRAGMA integrity_check` runs only when the caller asks for it, and the report says `not run` rather than zero when it does not.
- Row counts come from `sqlite_stat1` when available, or are marked not computed.

## Scope

**In:** `dfs/modules/forensics/sqlite_analyzer.py`, its CLI option, and the report fields that carry `integrity_check` and row counts.
**Out:** the analyzer's table/column inventory and the deep-check behaviour when it is requested.

## Acceptance criteria

- [ ] The measurement named in the finding's `Verify` line is taken before and after, with both numbers recorded: the default path performs no full-database read and still returns tables and columns.
- [ ] The same test fixtures produce identical structure output, and an explicit deep check still reports what it reports today.
