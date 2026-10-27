# Implementation Plan: Record an operation in the case even when its scope came from another manager

**Track:** record_operations_for_unknown_scopes_20261025
**Source finding:** DIFF-6 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write a test that records an operation with a scope id the manager never created and asserts an `exploit.operation` event exists (or that the call raises); it fails today on both counts.

## Phase 2: Fix

- [x] Look the scope up in the case's event chain when it is not in memory (or take `case_dir` on `record_operation`) and write the row; raise when the scope exists nowhere rather than skipping silently.

## Phase 3: Verify

- [x] Re-run the new test and `tests/unit/test_exploit_authorization_gate.py`.
- [x] Run `ruff check`, `ruff format --check` and `ty check`.

## Risks

- Rehydrating a scope from the trail must not accept a scope id belonging to a different case; the case directory has to be part of the lookup.

## Phase log (2026-10-26)

Landed in `9fb585d` and never ticked. A scope id the manager did not create is resolved against the case's own event chain, keyed by the case directory, and the operation is written as an `exploit.operation` event; a scope that exists nowhere raises instead of being skipped, and a dry run stays in memory.

Pinned by `tests/unit/test_exploit_case_audit.py`: `test_an_unknown_scope_refuses_or_writes_the_case_it_is_given` and `test_an_unknown_scope_dry_run_stays_in_memory`.
