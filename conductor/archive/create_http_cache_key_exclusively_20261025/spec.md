# Feature Specification: Create the HTTP cache key with its final mode, not `chmod` after

## Overview

`dfs/core/http.py:83` creates the cache key with `path.write_bytes(key)`, which uses the process umask (0644 under 022), and only the following line applies `os.chmod(path, 0o600)`. Between the two calls the AES key that encrypts every cached response is readable by any local account, and the file is long-lived, so one copy exposes every URL the examiner has fetched.

## Goals

- Create the key with owner-only permissions atomically, with no readable window.

## Scope

**In:** the key-creation branch in `dfs/core/http.py`.
**Out:** the cache format and eviction, which do not touch the key's mode.

## Acceptance criteria

- [ ] `pytest tests/unit/test_core_http.py -k cache_key_mode` — monkeypatch `os.chmod` to raise and assert the key still exists with mode 0600, proving the mode came from creation.
- [ ] A pre-existing key is reused rather than overwritten, matching today's `path.exists()` branch.
