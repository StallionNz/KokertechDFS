# Feature Specification: Stop stat-ing the whole HTTP cache directory on every cache write

## Overview

`dfs/core/http.py:203` calls `_evict_disk_cache()` at the end of every
`_cache_put`, and that function sorts the directory by
`key=lambda p: p.stat().st_mtime` (`dfs/core/http.py:210-212`). With the cache at
its configured 1,024 entries, every new response pays a listing plus 1,024
metadata calls to evict at most a handful of files, so the write can cost more
than the fetch it was meant to make cheap.

## Goals

- A cache write does not scan the cache directory unless the cache is over its
  limit.
- Eviction still removes the least recently used entries when it runs.

## Scope

**In:** `_cache_put`, `_evict_disk_cache` and the state that tracks cache size.
**Out:** the cache format, the TTL rules and the encryption of cached bodies.

## Acceptance criteria

- [ ] `pytest tests/unit/test_core_http.py -k 'evict'` passes: N writes against
      a full cache perform at most one directory scan.
- [ ] Eviction still brings the cache back under its limit and removes the
      least recently used files.
- [ ] The wrong outcome is no longer produced: an under-limit cache write does
      no directory scan.
