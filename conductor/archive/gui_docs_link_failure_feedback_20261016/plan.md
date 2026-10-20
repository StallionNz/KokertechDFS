# Implementation Plan: GUI docs-link failure feedback

Tracks F-9. Small track by design (report ranks it impact 2 / effort 1): four lines
of error handling plus a test that stops asserting the defect.

## Phase 1: Re-express the test, then fix the behaviour — DONE

- [x] Task: Re-express the old test as "a failed open reports an error AND keeps the link"
  - The old assertion (`html_before != dialog._body.toHtml()`) encoded the bug: it asserted that the body *changed* on failure, which is exactly the defect. Replaced by `test_failed_open_reports_error_and_keeps_link`, which asserts the anchor is still present and that a reason is shown. Added `test_failed_open_without_a_path_still_reports` (a link carrying no local file) and `test_successful_open_clears_any_error`.
  - Negative control: reinstating the old blank-the-body line makes both failure tests fail (`tests/gui/test_onboarding.py:232: AssertionError`); removing it makes them pass. The tests genuinely catch the old behaviour.
- [x] Task: Add a status label with an accessible name (R3)
  - `OnboardingDialog._status`, accessible name `"Manual link status"`, `COLORS['error']` styling, hidden until there is something to say — following the pattern `kokertechdfs/ui/status_bar.py` already uses.
- [x] Task: Fix `_open_manual_link` (`kokertechdfs/ui/onboarding.py:377`) to report and keep the link (R1/R2)
  - The body is no longer rewritten on failure, so the affordance survives. The message distinguishes "the link carried no file path" from "could not open <name>".
- [x] Task: Confirm the "manual not bundled" path is untouched (R6)
  - `_append_manual_link` clears any stale status and returns early when `_user_manual_path()` is `None`: no link, no error. That case is not a failure and is asserted as such.
  - Verify: `./.venv/Scripts/python.exe -m pytest tests/gui/test_onboarding.py -q` → **21 passed, exit 0**
- [x] Task: Conductor - User Manual Verification 'Phase 1: Re-express the test, then fix the behaviour' (Protocol in workflow.md)

### One correction made while implementing

`QLabel.isVisible()` is `False` even after `setVisible(True)` when the dialog has
never been `show()`n, which is the case for every offscreen GUI test. The status
assertions use `isHidden()` instead — the same check `tests/gui/test_status_bar`
uses for `_busy_label`. Using `isVisible()` would have made the new tests pass or
fail for reasons unrelated to the behaviour under test.

## Phase 2: Verify through the interface and record

- [x] Task: Run the onboarding GUI module in its own process
  - Verify: `./.venv/Scripts/python.exe -m pytest tests/gui/test_onboarding.py -q` → 21 passed
- [x] Task: Ruff is clean on both changed files (`ruff check`, `ruff format`)
- [x] Task: Record the change under `## [Unreleased]` in `CHANGELOG.md` and update `conductor/tracks.md`
- [x] Task: Conductor - User Manual Verification 'Phase 2: Verify through the interface and record' (Protocol in workflow.md)
  - Verified 2026-10-17 against the live tree: `pytest tests/gui/test_onboarding.py -q` → exit 0, 21 passed; the three named failure/success tests are present; the status label is accessible-named and error-coloured; whole suite green (1644 cases, 0 failed, 8 skipped). The negative control this plan records (reinstating the blank-the-body line fails both failure tests) was not re-run during verification — the behaviour it targets is gone from the source, which the live tests assert on every run.
