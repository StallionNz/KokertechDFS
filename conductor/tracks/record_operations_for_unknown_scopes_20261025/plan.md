# Implementation Plan: Record an operation in the case even when its scope came from another manager

**Track:** record_operations_for_unknown_scopes_20261025
**Source finding:** DIFF-6 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write a test that records an operation with a scope id the manager never created and asserts an `exploit.operation` event exists (or that the call raises); it fails today on both counts.

## Phase 2: Fix

- [ ] Look the scope up in the case's event chain when it is not in memory (or take `case_dir` on `record_operation`) and write the row; raise when the scope exists nowhere rather than skipping silently.

## Phase 3: Verify

- [ ] Re-run the new test and `tests/unit/test_exploit_authorization_gate.py`.
- [ ] Run `ruff check`, `ruff format --check` and `ty check`.

## Risks

- Rehydrating a scope from the trail must not accept a scope id belonging to a different case; the case directory has to be part of the lookup.
