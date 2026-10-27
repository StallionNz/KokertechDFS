# Feature Specification: Stop resetting an indicator's first_seen on every feed sync

## Overview

`dfs/modules/intelligence/ioc_db.py:51-54` writes indicators with
`INSERT OR REPLACE INTO iocs(ioc, kind, source, first_seen) VALUES (?, ?, ?, ?)`
against a table whose `ioc` column is the primary key. Re-importing the same
indicator therefore deletes the stored row and inserts a new one carrying the
current sync time, so `first_seen` holds the last import rather than the first
sighting, and `list_iocs`'s `ORDER BY first_seen DESC` is an import order.

## Goals

- A repeated import keeps the earliest recorded sighting of an indicator.
- The other columns still refresh from the newest feed payload.

## Scope

**In:** the upsert in `dfs/modules/intelligence/ioc_db.py` and any statement
that inserts the same rows elsewhere in that module.
**Out:** how feed payloads are fetched, and the meaning or storage of the
sighting value inside a payload (REPO-7 covers the feed's own timestamps).

## Acceptance criteria

- [ ] `pytest tests/unit/test_ioc_db.py -k 'first_seen'` passes: adding the
      same IOC twice with different timestamps keeps the earlier value.
- [ ] A second import still updates `kind` and `source`.
- [ ] The wrong outcome is no longer produced: `first_seen` is not rewritten by
      a sync.
