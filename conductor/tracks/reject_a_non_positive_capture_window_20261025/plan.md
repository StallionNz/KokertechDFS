# Implementation Plan: Do not claim a deauthentication that never ran

**Track:** reject_a_non_positive_capture_window_20261025
**Source finding:** DIFF-7 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Extend `test_deauth_capture_uses_its_timeout_window` with `timeout_s=0` and assert the error names the window; it fails today, returning the deauth wording.

## Phase 2: Fix

- [ ] Reject a non-positive `--timeout` at the Click boundary in `dfs_headless_cli/exploit/wifi.py`, and use the deauth wording in `dfs/modules/exploitation/wifi/handshake.py` only when `deauth_sent` is true.

## Phase 3: Verify

- [ ] Re-run the extended test and the rest of `tests/unit/test_wifi_handshake_paths.py`.
- [ ] Run `ruff check`, `ruff format --check` and `ty check`.

## Risks

- The existing capture-window behaviour (a positive window that elapses) must keep its current error text and exit status.
