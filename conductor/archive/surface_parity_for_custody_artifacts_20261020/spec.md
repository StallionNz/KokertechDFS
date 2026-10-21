# Spec: Surface parity for custody artifacts

## Overview

The TUI exposes two chain-of-custody actions. One of them, `report.chain_of_custody`,
writes a real custody document and registers it in the case. The other,
`case.chain_of_custody`, writes a JSON dump — into a file with a `.txt` suffix when
`format=txt|md` — and registers nothing. An operator who generates custody
evidence from the case screen gets a file on disk that the case manifest, the
export bundle, the lineage graph and the integrity report all omit.

## Problem and evidence

Finding **F-16** in `SCAN_REPORT_Dfs_20261020.md`:

- `dfs_headless_cli/_tui_callback_case.py:324` — the `case.chain_of_custody`
  branch resolves an output path, generates the payload, and returns.
- `dfs_headless_cli/_tui_callback_case.py:343` — for `txt`/`md` it writes
  `json.dumps(payload, indent=2)` into that path, so a text request produces
  JSON, not the text document `generate_chain_of_custody` can already emit.
- `dfs_headless_cli/_tui_callback_report.py:276` — the sibling action
  `report.chain_of_custody` builds the same payload, writes real text or HTML,
  and then registers the result through `_register_case_output` with category
  `chain-of-custody`.

Consequence: the artifact exists on disk but not in the case record, so a report
bundle handed to a second examiner is missing a custody document the operator
believes they filed. Both actions are labelled `functional` in the action
catalogue, so the surface cannot warn them apart.

## Requirements

1. `case.chain_of_custody` registers every file it writes, using the
   `_register_case_output` helper already exposed to the handler
   (`dfs_headless_cli/_tui_callback_case.py` binds it as `cb._register_case_output`),
   with category `chain-of-custody` and source command `case chain-of-custody`.
2. The registered path is the path actually written: the resolved default, a
   caller-supplied `output`, or nothing when no file is produced.
3. `format=txt` and `format=md` emit the human-readable document produced by
   `generate_chain_of_custody`, not a JSON serialization with a `.txt` suffix.
   This is a requirement of the same finding: a custody document that is JSON
   named `.txt` is the second half of the lie.
4. Registration failure must surface (return `_err` or raise) rather than be
   swallowed, because a silently unregistered custody file is the current defect.
5. `report.chain_of_custody` behaviour is unchanged; this track may not remove or
   rename either action. Merging the two actions is out of scope.

## Acceptance criteria

- New test: generate custody from `case.chain_of_custody` with `format=txt` on a
  fresh workspace, then assert the file exists **and** its path appears in the
  case manifest artifact list, e.g.

  ```bash
  ./.venv/Scripts/python.exe -m pytest \
    tests/unit/test_tui_callback_case_flows.py -q
  ```

  with a test asserting
  `summarize_case_manifest(case_dir)["artifacts"]` contains the written path
  (or `case_artifact_details` resolves it).
- The same test for `format=json` and for a caller-supplied `output` path.
- A text-format assertion: the written bytes contain `Chain of Custody` and do
  not start with `{`.
- Regression: `./.venv/Scripts/python.exe -m pytest tests/unit/test_tui_callback_action_matrix.py -q`
  stays green.
- `CHANGELOG.md` records the behaviour change under `## [Unreleased]`.

## Out of scope

- Consolidating `case.chain_of_custody` and `report.chain_of_custody` into one
  action; the names and help text suggest they are distinct entry points, and
  that decision belongs to the domain owner.
- Changing what the chain verifies — that is F-1 in the evidence-integrity track.
