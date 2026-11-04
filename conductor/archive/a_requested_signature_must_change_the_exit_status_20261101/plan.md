# Implementation Plan: A requested signature must change the exit status

**Track:** a_requested_signature_must_change_the_exit_status_20261101
**Source finding:** ENHANCE-3 in conductor/audits/ADVISORY_Dfs_20261031.md

## Phase 1: Red test

- [x] Task: Add the two CLI tests to `tests/unit/test_report_cli.py` and the TUI twin to `tests/unit/test_tui_callback_case_flows.py`; each patches `shutil.which` in `dfs.modules.reporting.chain_of_custody` to `None`, so the real signer's `unavailable` branch runs. Observed failing: exit 0 and `ok: True`.
- [x] Task: Assert the document and its recorded `signature_status` survive the refusal — the trail keeps what happened.

## Phase 2: Branch on the status

- [x] Task: Add `_signature_failure_reason` to `dfs_headless_cli/report.py`: `signed` returns `None`, every other status returns its reason.
- [x] Task: In `chain-of-custody`, register first, then exit 1 with the reason on stderr.
- [x] Task: In `certify`, report the reason and exit `code or 1`, so a case-record failure keeps its own status.
- [x] Task: In the TUI handler, return `_err` naming the saved path and the missing signature.

## Phase 3: Verify

- [x] Task: `tests/unit/test_report_cli.py`, `test_tui_callback_case_flows.py`, `test_report_signing.py`, `test_tui_callback_action_matrix.py` exit 0.
