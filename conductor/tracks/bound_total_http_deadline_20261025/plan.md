# Implementation Plan: Put a total deadline on threat-intel exchanges

**Track:** bound_total_http_deadline_20261025
**Source finding:** NV-2 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Validate the missing fact

- [ ] Read the config defaults for `timeout_s` and every caller that sets it; record the effective value in this plan. If the value is already small enough that a drip-feed ends in bounded time, close the track as not applicable and say why.

## Phase 2: Fix

- [ ] Track a deadline with `time.monotonic()` at entry and check it while reading chunks, aborting with `HttpError` independently of the per-socket timeout.

## Phase 3: Verify

- [ ] Re-run the fake-connection test: the call aborts at the deadline.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- A legitimate slow-but-progressing download must not be cut off early; the deadline must cover the whole exchange, not one chunk.
