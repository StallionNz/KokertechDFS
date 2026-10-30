# Implementation Plan: Narrow the event-chain claim, then anchor the record outside the case

**Track:** narrow_the_event_chain_claim_and_anchor_it_outside_20261031
**Source finding:** F-8 and F-16 in SCAN_REPORT_Dfs_20261031.md

## Phase 1: Red test, then the narrow claim

- [ ] Task: Write a reproduction test that builds a store with three events, executes `DELETE FROM events WHERE event_id = (SELECT MAX(event_id) FROM events)`, and pins today's verdict (`verified`). It is the assertion the docstring at `dfs/core/_case_store.py:74` currently contradicts, and Phase 3 replaces it with the mismatch assertion.
- [ ] Task: Narrow the docstring at `dfs/core/_case_store.py:74` to what is checked: an edited row, and a deletion from the middle. Add the sentence that a tail deletion is not detected, naming Phase 3 as where that changes.
- [ ] Task: Keep the returned `chain_head_sha256` (computed at `:103`) in the payload the report and the TUI already read, and state in the docstring that it is a fingerprint, not yet a check.

## Phase 2: Record the product decision

- [ ] Task: Write the decision into this plan: which artifact outside the case carries the anchor (the sealed report's digest, the exported bundle's `events.json` digest, the chain head), where a verifier obtains it, and what a mismatch reports. The report's §8.2 rejects an in-case anchor, so `case_manifest.json` and the store schema are out of bounds.
- [ ] Task: State in `docs/USER_MANUAL.md` what the case record does and does not detect until Phase 3 lands, so the shipped manual and the docstring tell one story.
- [ ] Task: Conductor - User Manual Verification 'Anchor decision recorded' (Protocol in workflow.md)

## Phase 3: Implement and compare the anchor

- [ ] Task: Add the recorded digest and chain head to the seal/certification path beside the existing FRE 902(14) certification (`dfs_headless_cli/report.py`), without adding a field the case's own writer can rewrite.
- [ ] Task: Compare the recorded values on verification and return a named `chain-head-mismatch` (with both values) instead of `verified` when they disagree; keep `unavailable` for a case with no events.
- [ ] Task: Invert the Phase 1 reproduction: the same tail deletion must now report `chain-head-mismatch` when the record is verified against the sealed artifact, and an untouched case must still read `verified`.
- [ ] Task: Prove it end to end: seal a case, delete its newest event, verify the sealed artifact and see the mismatch; then verify an untouched case and see `verified`.

## Phase 4: Verify

- [ ] Task: Re-run the Phase 1 test and the new mismatch cases: `./.venv/Scripts/python.exe -m pytest tests/unit/test_case_event_chain.py tests/unit/test_report_signing.py -q`.
- [ ] Task: Run `ruff check`, `ruff format --check`, `ty check` and the full suite, and update the changelog under `[Unreleased]` with the narrowed and the new verdict.
- [ ] Task: Conductor - User Manual Verification 'Record anchored outside the case' (Protocol in workflow.md)

## Risks

- An anchor stored inside the case is worse than none: it would let the report claim a check that a writer with case access can satisfy. Phase 2 must name an artifact that leaves the case.
- Narrowing the claim first will make an existing test or an archived verification record look wrong; that is the point, and the changelog entry should say so.
- A verification that reports `invalid` for a case sealed before this track exists would punish historical cases. The mismatch must be distinguishable from an absent anchor, which stays `unavailable`.
- Do not redefine `verified` before the decision is recorded; the accepted behaviour of an empty chain (`unavailable`) must survive unchanged.
