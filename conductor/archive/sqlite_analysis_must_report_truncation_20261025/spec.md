# Feature Specification: Report a capped SQLite analysis as truncated

## Overview

`dfs/modules/forensics/sqlite_analyzer.py:59-60` reads `sqlite_master` with
`LIMIT ?` bound to `max_tables * 4`, and the summary built at
`dfs/modules/forensics/sqlite_analyzer.py:128-129` reports `table_count` and
`object_count` with no `truncated` or hidden count. A 500-table database is
therefore reported as a 200-table one, and the tables left out are
indistinguishable from tables that never existed.

## Goals

- A capped analysis says it was capped, and how much it left out.
- An uncapped analysis keeps reporting exactly the counts it has today.

## Scope

**In:** the `sqlite_master` read, the summary payload, and the text/JSON/HTML
surfaces that render it.
**Out:** the per-table analysis itself and the deep-integrity work (PERF-10).

## Acceptance criteria

- [ ] `pytest tests/unit/test_forensics_sqlite_analyzer.py -k 'truncated'`
      passes: `max_tables + 5` tables report `truncated=True`.
- [ ] An uncapped database still reports `truncated=False` and unchanged
      counts.
- [ ] The wrong outcome is no longer produced: a truncated table list is never
      presented as complete.
