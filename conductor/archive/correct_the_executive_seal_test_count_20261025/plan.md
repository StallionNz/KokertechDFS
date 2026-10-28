# Implementation Plan: Correct the executive-seal test count in the changelog

**Track:** correct_the_executive_seal_test_count_20261025
**Source finding:** DIFF-9 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] `pytest tests/unit/test_record_verdict_surfaces.py -k executive --collect-only` prints five tests, against the six the changelog claims. — not reproduced in this pass (the phase log says what was proven instead).

## Phase 2: Fix

- [x] Change `six` to `five`, or replace the count with the five test names so the claim cannot drift.

## Phase 3: Verify

- [x] Re-read the bullet against the collected test list.
- [x] `check_doc_paths.py` still exits 0.

## Risks

- None beyond the count: the bullet describes behaviour that is pinned, and the five tests are the ones to name.

## Phase log (2026-10-28)

Landed in `db9ef37`, the same change as `SPEC-3` from spec mode. The changelog
entry now reads "Pinned by five tests — the verified, invalid, unverified, empty
and unchecked seal states", and the five it names are present in
`tests/unit/test_record_verdict_surfaces.py`:
`test_the_executive_seal_names_the_custody_chain`,
`test_a_modified_artifact_is_an_invalid_chain_not_a_case_verdict`,
`test_a_missing_artifact_is_an_unverified_chain`,
`test_an_empty_inventory_claims_no_custody_verification` and
`test_a_report_without_an_integrity_block_claims_no_custody_verdict` — counted on
2026-10-28. The Phase 1 box describes the stale six and stays open.
