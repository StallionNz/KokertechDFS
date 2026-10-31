# Feature Specification: Feed sync must not lock every feed after the first

## Overview

`sync_ioc_feeds` opened one connection (`dfs/modules/intelligence/ioc_db.py:169`)
and wrote each feed's state through it without committing inside the loop, while
`add_iocs` opened a second connection per feed. After the first feed, the outer
connection held an uncommitted write transaction, so the next feed's insert
waited five seconds and was recorded as `status: "error"`,
`database is locked`. With the usual two-feed configuration half the indicator
set never landed, and the sync reported success for the run.

Found as `ENHANCE-5` in `conductor/audits/ADVISORY_Dfs_20261031.md`, and
reproduced there with two synthetic feeds.

## Goals

- One connection for the whole sync.
- One transaction per feed: its indicators and its state row commit together.
- A feed that fails leaves no half-written indicators behind.

## Scope

**In:** `add_iocs` (an optional caller-owned connection) and `sync_ioc_feeds` in
`dfs/modules/intelligence/ioc_db.py`.

**Out:** the schema, the feed loaders, and the HTTP layer.

## Acceptance criteria

- [x] Two feeds returning one indicator each both report `updated`, and both
      indicators are listed afterwards.
- [x] A caller that passes no connection gets the old behaviour: `add_iocs`
      opens the database, commits and closes it.
- [x] An erroring feed rolls back its partial writes before its error row is
      written, so the recorded failure does not also leave half a feed.
