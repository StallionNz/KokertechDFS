# Implementation Plan: Surface parity for custody artifacts

Fixes finding F-16 from `SCAN_REPORT_Dfs_20261020.md`: the TUI's
`case.chain_of_custody` writes a file nobody registers, and writes JSON into a
`.txt` when a text document was asked for.

## Phase 1: Register what the TUI custody action writes

- [x] Task: Write a failing test in `tests/unit/test_tui_callback_case_flows.py`
      that runs `case.chain_of_custody` with `format=txt` on a fresh workspace and
      asserts the written path is present in the case manifest. It must fail
      today because nothing registers the file.
- [x] Task: Add the same assertion for `format=json` and for an explicit `output`
      path, so the default-output and caller-output branches are both pinned.
- [x] Task: In `dfs_headless_cli/_tui_callback_case.py`, call the already-bound
      `_register_case_output` after the write, with category `chain-of-custody`
      and `source_command="case chain-of-custody"`; return `_err` if registration
      fails instead of reporting success.
- [x] Task: For `format=txt|md`, write `generate_chain_of_custody(...)` output
      rather than `json.dumps`, and assert the file starts with `Chain of Custody`.
- [x] Task: Verify with
      `./.venv/Scripts/python.exe -m pytest tests/unit/test_tui_callback_case_flows.py -q`
      and `./.venv/Scripts/python.exe -m pytest tests/unit/test_tui_callback_action_matrix.py -q`.
- [x] Task: Record the change under `## [Unreleased]` in `CHANGELOG.md`.
- [x] Task: Conductor - User Manual Verification 'Phase 1: Register what the TUI custody action writes' (Protocol in workflow.md)


## Verification record (2026-10-21)

| Criterion | Command / test | Result |
|---|---|---|
| R1, txt path is in the manifest | `pytest tests/unit/test_tui_callback_case_flows.py -q` | `case.chain_of_custody format=txt` writes a document starting "Chain of Custody" and registers it as `chain-of-custody` |
| R1, json and explicit output | same (`test_tui_callback_case_chain_of_custody_json_and_custom_output_are_registered`) | both branches register the written file |
| R1, registration failure | same (`..._surfaces_a_registration_failure`) | the action returns an error instead of success |
| R2, adjacent surfaces | `pytest tests/unit/test_tui_callback_case_flows.py tests/unit/test_tui_callback_action_matrix.py -q` | 13 passed, exit 0 |
| Commit | `d29da19` | |
