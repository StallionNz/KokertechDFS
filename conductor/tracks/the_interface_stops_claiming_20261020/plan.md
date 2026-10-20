# Implementation Plan: The interface stops claiming

Findings F-10, F-11 and F-12 from `SCAN_REPORT_Dfs_20261020.md`. Order: the
bookmark first because it is the only one that puts a false statement into the
case record; the dialog second because it destroys work; the empty state last
because it is a wording defect with the lowest harm.

All GUI tests run offscreen (`QT_QPA_PLATFORM=offscreen`, already set by
`conftest.py`), and every task's test must fail before the change it describes.

## Phase 1: A bookmark that exists (F-10)

- [ ] Task: Add `tests/gui/test_evidence_bookmark.py` first: with a temporary case
  active, call `_on_evidence_flagged` and assert the case manifest's artifact
  count increased and the status message names the record; without an active
  case, assert the handler claims no case write.
- [ ] Task: Implement the write behind `_on_evidence_flagged`
  (`kokertechdfs/ui/main_window.py:792`): register a JSON bookmark through the
  case store (`register_case_artifact`), carrying the flagged payload and the
  action id, and report the artifact id in the message.
- [ ] Task: Replace the payload's free-prose `status` (`self.banner.text()`) with
  the result's `ok`/`empty`/`failed` value so a bookmark can be filtered later.
- [ ] Task: Disable the flag control, with an accessible explanation, when no
  case is active; keep the current message for the disabled state honest.
- [ ] Task: Verify `pytest tests/gui/test_evidence_bookmark.py -q` and then
  `pytest tests/gui -q`.
- [ ] Task: Conductor - User Manual Verification 'Phase 1: A bookmark that exists (F-10)' (Protocol in workflow.md)

## Phase 2: The dialog stops offering a false choice (F-11)

- [ ] Task: Add `tests/gui/test_case_switch_dialog.py` first: drive
  `_open_case_browser` with a fake `QMessageBox.warning` and an open module
  window, and assert the raised dialog offers no **Save** button.
- [ ] Task: Change the dialog at `kokertechdfs/ui/main_window.py:918` to
  `Discard | Cancel`, with text that states open module windows will be closed
  and their results discarded; drop the comment that documents the old behaviour
  at `:925`.
- [ ] Task: Keep the Ctrl/escape path: Cancel must still return without closing
  anything, and the test asserts no window was closed on Cancel.
- [ ] Task: Verify `pytest tests/gui/test_case_switch_dialog.py -q` and
  `pytest tests/gui -q`.
- [ ] Task: Conductor - User Manual Verification 'Phase 2: The dialog stops offering a false choice (F-11)' (Protocol in workflow.md)

## Phase 3: Completed but empty (F-12)

- [ ] Task: Add a case to `tests/gui/test_result_view_payloads.py` first:
  `ResultView().show_result({"ok": True})` must not show "Run an action to see
  results here.".
- [ ] Task: Add a completed-empty state to
  `kokertechdfs/ui/result_view.py` (near the placeholder at `:207`) used when a
  result has arrived but carries no rows, and reserve the existing placeholder
  for the pre-first-result state.
- [ ] Task: Give the new state an accessible name so it is announced, and keep
  the "Completed" banner semantics unchanged.
- [ ] Task: Record all three findings under `## [Unreleased]` in `CHANGELOG.md`.
- [ ] Task: Verify `pytest -m "not integration" -q`, `ruff check .`,
  `ruff format --check .` and `ty check`.
- [ ] Task: Conductor - User Manual Verification 'Phase 3: Completed but empty (F-12)' (Protocol in workflow.md)
