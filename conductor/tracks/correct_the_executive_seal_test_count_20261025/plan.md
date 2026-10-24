# Implementation Plan: Correct the executive-seal test count in the changelog

**Track:** correct_the_executive_seal_test_count_20261025
**Source finding:** DIFF-9 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] `pytest tests/unit/test_record_verdict_surfaces.py -k executive --collect-only` prints five tests, against the six the changelog claims.

## Phase 2: Fix

- [ ] Change `six` to `five`, or replace the count with the five test names so the claim cannot drift.

## Phase 3: Verify

- [ ] Re-read the bullet against the collected test list.
- [ ] `check_doc_paths.py` still exits 0.

## Risks

- None beyond the count: the bullet describes behaviour that is pinned, and the five tests are the ones to name.
