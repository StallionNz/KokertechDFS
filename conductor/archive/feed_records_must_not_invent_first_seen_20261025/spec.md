# Feature Specification: Stop inventing first_seen for indicators taken from a feed snapshot

## Overview

`dfs/modules/intelligence/ioc_db.py:244`, `:193` and `:218` build
`IocRecord(..., first_seen=now())` for every loader, while the payloads they
visit carry their own creation or modification times that no loader reads. An
OTX pulse created three months ago is therefore stored with today's timestamp,
so anything that dates or orders indicators by `first_seen` states when Dfs ran.

## Goals

- An indicator imported from a payload is dated by the payload's own timestamp
  when it has one.
- A payload without a usable timestamp falls back to the import time and says
  which one was used.

## Scope

**In:** the three record-building sites in `dfs/modules/intelligence/ioc_db.py`
and the field they populate.
**Out:** the upsert behaviour (REPO-3), and the feed client/caching layer.

## Acceptance criteria

- [ ] `pytest tests/unit/test_ioc_db.py -k 'feed_timestamp'` passes: a pulse
      with created/modified fields yields that timestamp, not the import time.
- [ ] A payload with no timestamp still imports, marked with the import time.
- [ ] The wrong outcome is no longer produced: `first_seen` is never the import
      time when the feed supplied one.
