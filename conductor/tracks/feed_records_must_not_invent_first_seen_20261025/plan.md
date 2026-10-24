# Implementation Plan: Stop inventing first_seen for indicators taken from a feed snapshot

**Track:** feed_records_must_not_invent_first_seen_20261025
**Source finding:** REPO-7 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Add the failing test from the `Verify` line: a pulse carrying a created
      timestamp currently yields the import time.

## Phase 2: Fix

- [ ] Read the payload's own timestamp at each of the three building sites and
      fall back to the import time only when it is absent.
- [ ] Name the stored field for what it holds, so a reader is not told the
      value is a first sighting when it is an import date.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`,
      `ruff format --check` and `ty check`.

## Risks

- Timestamps arrive in several formats across feeds; parsing must not turn an
  unreadable value into a zero date, which would sort before every real one.
