# Implementation Plan: Surface parity for custody artifacts

Fixes finding F-16 from `SCAN_REPORT_Dfs_20261020.md`: the TUI's
`case.chain_of_custody` writes a file nobody registers, and writes JSON into a
`.txt` when a text document was asked for.

## Phase 1: Register what the TUI custody action writes

- [ ] Task: Write a failing test in `tests/unit/test_tui_callback_case_flows.py`
      that runs `case.chain_of_custody` with `format=txt` on a fresh workspace and
      asserts the written path is present in the case manifest. It must fail
      today because nothing registers the file.
- [ ] Task: Add the same assertion for `format=json` and for an explicit `output`
      path, so the default-output and caller-output branches are both pinned.
- [ ] Task: In `dfs_headless_cli/_tui_callback_case.py`, call the already-bound
      `_register_case_output` after the write, with category `chain-of-custody`
      and `source_command="case chain-of-custody"`; return `_err` if registration
      fails instead of reporting success.
- [ ] Task: For `format=txt|md`, write `generate_chain_of_custody(...)` output
      rather than `json.dumps`, and assert the file starts with `Chain of Custody`.
- [ ] Task: Verify with
      `./.venv/Scripts/python.exe -m pytest tests/unit/test_tui_callback_case_flows.py -q`
      and `./.venv/Scripts/python.exe -m pytest tests/unit/test_tui_callback_action_matrix.py -q`.
- [ ] Task: Record the change under `## [Unreleased]` in `CHANGELOG.md`.
- [ ] Task: Conductor - User Manual Verification 'Phase 1: Register what the TUI custody action writes' (Protocol in workflow.md)
