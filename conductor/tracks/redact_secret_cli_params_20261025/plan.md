# Implementation Plan: Redact secret-bearing CLI options before they are logged

**Track:** redact_secret_cli_params_20261025
**Source finding:** SEC-3 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing test named in the finding's `Verify` line and confirm it fails for the stated reason: the sentinel param appears in the captured log and in the formatted crash report.

## Phase 2: Fix

- [ ] Add a key filter in the caller of `_safe_value` that replaces the value of any parameter matching `password|passwd|token|secret|api_key|key` with `"***"` for the record only, leaving execution with the real value.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- Over-broad name matching could redact an innocuous parameter such as a case id; keep the pattern anchored to credential-shaped names and test the non-secret case.
