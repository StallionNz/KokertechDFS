# Implementation Plan: Create the HTTP cache key with its final mode, not `chmod` after

**Track:** create_http_cache_key_exclusively_20261025
**Source finding:** SEC-7 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing test named in the finding's `Verify` line and confirm it fails for the stated reason: with `os.chmod` disabled the key is group/world readable.

## Phase 2: Fix

- [ ] Replace the write and chmod with `os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)` and `os.write(fd, key)`, treating `FileExistsError` like the existing `path.exists()` branch.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- A cache key created by an older version has mode 0600 already; reuse must not fail on `O_EXCL`.
