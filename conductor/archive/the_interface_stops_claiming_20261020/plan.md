# Implementation Plan: The interface stops claiming

Findings F-10, F-11 and F-12 from `SCAN_REPORT_Dfs_20261020.md`. Order: the
bookmark first because it is the only one that puts a false statement into the
case record; the dialog second because it destroys work; the empty state last
because it is a wording defect with the lowest harm.

All GUI tests run offscreen (`QT_QPA_PLATFORM=offscreen`, already set by
`conftest.py`), and every task's test must fail before the change it describes.

## Phase 1: A bookmark that exists (F-10)

- [x] Task: Add `tests/gui/test_evidence_bookmark.py` first: with a temporary case
  active, call `_on_evidence_flagged` and assert the case manifest's artifact
  count increased and the status message names the record; without an active
  case, assert the handler claims no case write.
- [x] Task: Implement the write behind `_on_evidence_flagged`
  (`kokertechdfs/ui/main_window.py:792`): register a JSON bookmark through the
  case store (`register_case_artifact`), carrying the flagged payload and the
  action id, and report the artifact id in the message.
- [x] Task: Replace the payload's free-prose `status` (`self.banner.text()`) with
  the result's `ok`/`empty`/`failed` value so a bookmark can be filtered later.
- [x] Task: Disable the flag control, with an accessible explanation, when no
  case is active; keep the current message for the disabled state honest.
- [x] Task: Verify `pytest tests/gui/test_evidence_bookmark.py -q` and then
  `pytest tests/gui -q`.
- [x] Task: Conductor - User Manual Verification 'Phase 1: A bookmark that exists (F-10)' (Protocol in workflow.md)

## Phase 2: The dialog stops offering a false choice (F-11)

- [x] Task: Add `tests/gui/test_case_switch_dialog.py` first: drive
  `_open_case_browser` with a fake `QMessageBox.warning` and an open module
  window, and assert the raised dialog offers no **Save** button.
- [x] Task: Change the dialog at `kokertechdfs/ui/main_window.py:918` to
  `Discard | Cancel`, with text that states open module windows will be closed
  and their results discarded; drop the comment that documents the old behaviour
  at `:925`.
- [x] Task: Keep the Ctrl/escape path: Cancel must still return without closing
  anything, and the test asserts no window was closed on Cancel.
- [x] Task: Verify `pytest tests/gui/test_case_switch_dialog.py -q` and
  `pytest tests/gui -q`.
- [x] Task: Conductor - User Manual Verification 'Phase 2: The dialog stops offering a false choice (F-11)' (Protocol in workflow.md)

## Phase 3: Completed but empty (F-12)

- [x] Task: Add a case to `tests/gui/test_result_view_payloads.py` first:
  `ResultView().show_result({"ok": True})` must not show "Run an action to see
  results here.".
- [x] Task: Add a completed-empty state to
  `kokertechdfs/ui/result_view.py` (near the placeholder at `:207`) used when a
  result has arrived but carries no rows, and reserve the existing placeholder
  for the pre-first-result state.
- [x] Task: Give the new state an accessible name so it is announced, and keep
  the "Completed" banner semantics unchanged.
- [x] Task: Record all three findings under `## [Unreleased]` in `CHANGELOG.md`.
- [x] Task: Verify `pytest -m "not integration" -q`, `ruff check .`,
  `ruff format --check .` and `ty check`.
- [x] Task: Conductor - User Manual Verification 'Phase 3: Completed but empty (F-12)' (Protocol in workflow.md)


## Verification record (2026-10-21)

| Criterion | Command / test | Result |
|---|---|---|
| R1, a bookmark is a case artifact | `pytest tests/gui/test_evidence_bookmark.py -q` | artifact `evidence-bookmark`, `source_command=gui.evidence.flag`, payload `status` is the result's ok/empty/failed value |
| R1, no case means no claim | same (`test_flagging_without_a_case_does_not_claim_a_case_write`) | status says "not filed"; "bookmarked to" appears nowhere |
| R1, failure is reported | same (`test_a_failed_bookmark_is_reported_as_a_failure`) | the status is an error and the manifest stays empty |
| R1, control needs a case | same (`test_the_flag_control_needs_an_active_case`) | disabled with the accessible explanation, enabled by `set_case_active(True)` |
| R2, Discard/Cancel only | `pytest tests/gui/test_case_switch_dialog.py -q` | no Save button; Cancel closes nothing |
| R3, completed-empty state | `pytest tests/gui/test_result_view_payloads.py -q` | text says completed, accessible name "Completed with no rows", reset to "No data" on clear |
| Regression | `pytest` over the three GUI files | 11 passed, exit 0 |
| Commits | `1f346d3` (track), `f4eec02` (flag control), `2d834b2` (accessible name) | |
