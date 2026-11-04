# Implementation Plan: Feed sync must not lock every feed after the first

**Track:** feed_sync_must_not_lock_every_feed_after_the_first_20261101
**Source finding:** ENHANCE-5 in conductor/audits/ADVISORY_Dfs_20261031.md

## Phase 1: Red test

- [x] Task: Add `test_two_feeds_in_one_sync_do_not_lock_each_other_out` to `tests/unit/test_ioc_db.py`: two `stix_url` feeds, one indicator each, `force=True`. Observed failing: `['updated', 'error']`.

## Phase 2: One connection, one transaction per feed

- [x] Task: Give `add_iocs` an optional `con`; when it is passed, the caller owns the transaction and `add_iocs` neither commits nor closes.
- [x] Task: Pass the sync's connection in, commit after each feed's state write, and roll back before recording a feed's error.

## Phase 3: Verify

- [x] Task: `tests/unit/test_ioc_db.py` and `tests/unit/test_intel_cli_commands.py` exit 0.

## Risks

- A caller that passes its own connection now owns commit and rollback; only the
  sync does, and it commits on both the success and the error path.
- Rolling back before writing the error row means a feed that fails halfway
  keeps no indicators at all — the alternative was a set the run reports as
  failed while half of it is readable.
