# Feature Specification: Stop holding the HTTP rate-limit lock while sleeping

## Overview

`dfs/core/http.py:250-259` takes `_rate_lock`, reads the per-host last-call
time, and calls `time.sleep(wait)` while still holding the lock. The limiter is
meant to be per host, but the sleep serialises every HTTP caller in the process:
two threads fetching from different hosts queue behind each other, so N
concurrent lookups cost N waits instead of the per-host interval.

## Goals

- A wait for one host does not block a request to another host.
- The per-host interval is still honoured for requests to the same host.

## Scope

**In:** `_rate_limit` and its state in `dfs/core/http.py`.
**Out:** the retry/backoff logic above it and the per-call timeout (SEC-4,
NV-2).

## Acceptance criteria

- [ ] `pytest tests/unit/test_core_http.py -k 'rate_limit_concurrent'` passes:
      two threads on different hosts finish in well under `2 x interval`.
- [ ] Sequential calls to the same host still leave at least `min_interval`
      between them.
- [ ] The wrong outcome is no longer produced: an unrelated host is never
      delayed by another host's wait.
