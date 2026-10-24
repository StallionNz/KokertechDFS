# Implementation Plan: Do not turn an arbitrary directory into a case store when a scope is created

**Track:** refuse_a_scope_outside_a_case_20261025
**Source finding:** DIFF-4 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write a test that calls `create_scope(case_dir=<fresh empty tmp dir>)` and asserts `AuditTrailError`; it fails today because the store is created.

## Phase 2: Fix

- [ ] Before writing, require an existing case (`CaseStore.exists(case_dir)` or a manifest) and raise `AuditTrailError` naming the path otherwise; keep `CaseStore.open`'s creating behaviour for the case lifecycle that owns it.

## Phase 3: Verify

- [ ] Re-run the new test plus `tests/unit/test_exploit_authorization_gate.py` and the exploit CLI tests.
- [ ] Run `ruff check`, `ruff format --check` and `ty check`.

## Risks

- The GUI and CLI create a case before recording exploits; verify each call site that passes `case_dir` still finds an existing case, or the change turns a working flow into a refusal.
