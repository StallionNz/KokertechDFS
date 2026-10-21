# The interface stops claiming

## Overview

Three places in the desktop surface either report an effect that did not happen
or erase a distinction the product treats as non-negotiable. "⭐ Evidence
Bookmarked to Case" is painted immediately after the flag button is pressed
(`kokertechdfs/ui/result_view.py:352`) while the only handler ignores its payload
and sets a status message (`kokertechdfs/ui/main_window.py:792`) — nothing is
written anywhere. The case-switch dialog offers **Save**, **Discard** and
**Cancel** with "Unsaved results may be lost"
(`kokertechdfs/ui/main_window.py:918`), then closes every module window for any
answer except Cancel, under the comment "save or discard — they close either way"
(`:925`). And a result that ran successfully but returned no rows displays the
placeholder "Run an action to see results here."
(`kokertechdfs/ui/result_view.py:207`) beneath a green "Completed" banner,
collapsing `empty` into `not run`.

## Problem and evidence

- **F-10 — the bookmark is a message, not a record.** `_flag_current_evidence`
  emits `evidenceFlagged` and shows the bookmark banner
  (`kokertechdfs/ui/result_view.py:352`). `_on_evidence_flagged`
  (`kokertechdfs/ui/main_window.py:792`) takes the payload, ignores it, and calls
  `set_message("⭐ Finding flagged and bookmarked to ...", duration_ms=3000)`.
  Observed: no case-store row, no manifest entry, no artifact — the operator is
  told twice that a finding was filed and the case does not contain it. The
  payload's `status` is free prose (`self.banner.text()`), not `ok`/`empty`/
  `failed`, so even a later reader could not filter on it.
- **F-11 — Save and Discard are the same button.** The dialog at
  `kokertechdfs/ui/main_window.py:918` offers `Save | Discard | Cancel`; only
  Cancel returns early; every other answer falls through to the close loop and
  the comment at `:925` admits it. Observed: the operator who chooses the careful
  option loses the results exactly as if they had clicked Discard.
- **F-12 — an empty result looks like an unrun action.** `result_view.py:207`
  sets the placeholder for `data is None`, which is also the shape of a
  successful action that found nothing. Observed: the banner says "Completed"
  while the body says "Run an action to see results here." No GUI test exercises
  `show_result` without `data`, so the defect is invisible to the suite.

## Requirements

1. **R1 (F-10).** Flagging evidence with an active case writes a bookmark that
   the case can produce later: a registered case artifact (JSON, one per
   bookmark) or a manifest note, either of which appears in the case store and in
   `summarize_case_manifest`. The confirmation names what was written; a failure
   says it failed.
2. **R2 (F-10).** Without an active case the action must not claim a case write:
   either the control is disabled with an explanation, or the message states the
   bookmark could not be filed outside a case.
3. **R3 (F-11).** The case-switch dialog must stop offering a choice it does not
   honour. The chosen resolution is to remove **Save** and state the consequence
   in the text ("open module windows will be closed and their results
   discarded"), because no save path exists for module-window results today.
4. **R4 (F-12).** A result that completed with no rows renders a completed-empty
   state that is textually distinct from "no action has run"; the pre-action
   placeholder is only shown before the first result.
5. **R5.** Each behavioural change is covered by a GUI test that fails before the
   change, run with `QT_QPA_PLATFORM=offscreen`.

## Acceptance criteria

- `pytest tests/gui/test_evidence_bookmark.py -q` passes and asserts, with a
  temporary case active, that flagging evidence increments the case manifest's
  artifact count and that the new record names the flagged evidence; with no
  active case it asserts the action does **not** claim a case write (R1, R2).
- `pytest tests/gui/test_case_switch_dialog.py -q` passes and asserts the dialog
  offers no **Save** button and that its text states open module windows will be
  closed and their results discarded (R3).
- `pytest tests/gui/test_result_view_payloads.py -q` passes with a case that
  calls `ResultView().show_result({"ok": True})` and asserts the body text is not
  "Run an action to see results here." and mentions completion (R4).
- The two former `main_window.py` handlers (`_on_evidence_flagged`,
  `_open_case_browser`) are no longer untested: `grep -c "_on_evidence_flagged"
  tests/gui/` is greater than zero.
- `pytest -m "not integration" -q`, `ruff check .`, `ruff format --check .` and
  `ty check` stay green.

## Non-functional bounds

- Bookmarking must not block the UI thread: the write is a local case-store
  operation and completes inside the existing handler, or is dispatched through
  the existing worker lane if it exceeds a few milliseconds.
- A bookmark failure must leave the case unchanged rather than half-written; the
  case store's existing atomic registration path is reused.
- No new dependency, and no network access on any of the three paths.
- The dialog stays keyboard-accessible: removing a button must not remove the
  escape (Cancel) path, and focus order is unchanged.

## Out of scope

- Building a general "save module-window results" feature. R3 resolves F-11 by
  removing the misleading option; implementing persistence for module windows is
  a separate capability and is not proposed here.
- Redesigning the result view's visual hierarchy, or changing the theme.
- Adding bookmarks to the TUI or CLI surfaces; this track is the desktop surface,
  and §9 of the scan sequences surface parity separately.
