# Feature Specification: Narrow the event-chain claim, then anchor the record outside the case

## Overview

`dfs/core/_case_store.py:86-99` recomputes the case store's hash chain by comparing
each row's `previous_hash` to its predecessor and accepting `None` for the first row.
Nothing compares the final digest or the row count to an expectation, so deleting the
newest rows — the record of the most recent actions, the likeliest tamper — still
returns `{"status": "verified"}`. The docstring at `:74` states the opposite: that the
chain makes "a deleted or edited row detectable". `chain_head_sha256` is computed at
`:103` and printed at `dfs_headless_cli/report.py:193`, but no check ever compares it to
a stored value.

The report's §8.2 records the resolved position, argued independently by three persona
passes: an anchor written inside the case is rewritable by the same principal who can
delete the events, so adding one would publish a stronger claim with no more evidence.
The honest order is to narrow the written claim first, then decide what leaves the case
— the sealed report's digest, the exported bundle's `events.json` digest and the chain
head, recorded in the FRE 902(14) certification — and compare against that.

## Goals

- Make the docstring and the verified verdict say exactly what the check performs.
- Pin the tail-deletion case with a test, so the narrow claim cannot silently regress
  into the broader one.
- Decide, in writing, what artifact outside the case acts as the anchor, then implement
  it and report a mismatch.

## Scope

**In:** the `verify_event_chain` docstring and its returned verdict, the test that
deletes the newest event, the seal/certification record and the verification path that
compares it, and the manual sentence describing what the chain detects.

**Out:** new columns or a new anchor field inside `case_manifest.json` or the case
store (explicitly rejected by §8.2); a migration that changes the events schema; any
change to what an event means.

## Acceptance criteria

- [ ] The docstring and the returned status agree: the chain detects an edited row and a
      deletion from the middle, and states that a tail deletion is not detected until
      Phase 3 lands.
- [ ] A test deletes `MAX(event_id)` from a fixture store and asserts the narrow verdict,
      so the claim and the behaviour are pinned together.
- [ ] Phase 2 records the decision — what leaves the case and where it is stored — in
      this track's plan, with the reason, before any code is written.
- [ ] Phase 3 compares the recorded digest and chain head on verification and reports a
      named mismatch instead of `verified` when they disagree.
- [ ] `pytest tests/unit/test_case_event_chain.py tests/unit/test_report_signing.py -q`
      passes, and `ruff check`, `ruff format --check` and `ty check` are clean.
