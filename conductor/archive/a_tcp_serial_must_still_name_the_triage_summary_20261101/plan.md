# Implementation Plan: A TCP serial must still name the triage summary

**Track:** a_tcp_serial_must_still_name_the_triage_summary_20261101
**Source finding:** ENHANCE-8 in conductor/audits/ADVISORY_Dfs_20261031.md

## Phase 1: Red test

- [x] Task: Add `test_a_tcp_serial_still_writes_and_registers_the_triage_summary` to `tests/gui/test_gui_enhancements.py` with serial `192.168.1.5:5555`. Observed failing: no summary file, so nothing registered.

## Phase 2: One filename component

- [x] Task: Move `safe_record_name` to `dfs/core/path_safety.py`; `_scope_case` imports it and re-exports it for the exploit commands that import it from there.
- [x] Task: Sanitize the serial in the filename and set an error status when the write fails.

## Phase 3: Verify

- [x] Task: `tests/gui/test_gui_enhancements.py` exit 0 (21 passed), `tests/unit/test_exploit_cli_wrappers.py` and the path-safety tests exit 0.
