# Specification: GUI docs-link failure feedback

**Track type:** `bugfix` · **Rank 6** · **Findings:** F-9 (scan report §6, ranked §8.4 #6)

## Overview

When the onboarding quickstart's manual link fails to open, the dialog silently
erases the link and says nothing.

`kokertechdfs/ui/onboarding.py:377`:

```python
target = url.toLocalFile()
if not target or not open_exported_file(target):
    self._body.setPlainText(_PAGES[self._page_index][1])
```

The operator clicks "Open the complete user manual", nothing opens, and **the
control they clicked disappears** — the one affordance that would let them try
again. There is no message, no reason, and no retry.

Compare `kokertechdfs/ui/main_window.py:995`, which handles the same failure with
an explicit `set_error("Module reference not found")`. The onboarding dialog is the
inconsistent one.

Why the existing test did not catch it: `tests/gui/test_onboarding.py:205`
asserted that the body *changed* after a failed open. That is a test of the bug,
not of the intent — and while `docs/` was missing (F-1) the link was never
rendered at all, so the reset was a no-op and the assertion failed for an
unrelated reason. Now that F-1 has landed, that test passes *because* the buggy
behaviour is still there.

## Goals

1. A failed open tells the user why.
2. The failure does not destroy the affordance — the link stays so it can be retried.
3. The test asserts the intended behaviour, not the current behaviour.

## Requirements

- **R1** (F-9): on failure, the dialog reports the reason in its own status area
  (and/or a `QMessageBox`). Silence is not acceptable.
- **R2** (F-9): on failure, the manual link **remains in the body** and stays
  clickable.
- **R3** (F-9): the message is accessible — a status label with an accessible name
  and a colour that marks it as an error, following
  `kokertechdfs/ui/status_bar.py` (which does this correctly) rather than inventing
  a pattern.
- **R4** (F-9): on success, behaviour is unchanged: the manual opens and the body
  is left intact.
- **R5** (F-9): `tests/gui/test_onboarding.py` is re-expressed to assert the new
  contract — "a failed open reports an error and leaves the link in place" — and
  the old assertion that the body mutates on failure is removed because it
  encoded the defect.
- **R6**: the failure path is distinguishable in tests from the "manual not
  bundled" path (F-1's `_user_manual_path() is None`), which correctly renders no
  link at all and must keep doing so.

## Non-Functional Requirements

- No new dependency; PySide6 widgets already in use.
- The failure path must not raise, and must not block the dialog.

## Dependencies

- **Rank 1** (overlapping test surface: `tests/gui/test_onboarding.py`). Report
  §8.1 explicitly declined to merge F-9 into F-1 — they share a surface but not a
  cause. F-1 is a missing directory; F-9 is a four-line error-handling omission
  that is still wrong once the directory exists.

## Acceptance Criteria

- [ ] `./.venv/Scripts/python.exe -m pytest tests/gui/test_onboarding.py -q` → exit 0.
- [ ] A test drives a failed open and asserts: (a) an error message is shown, and (b) the anchor is **still present** in `dialog._body.toHtml()`.
- [ ] A test asserts the `_user_manual_path() is None` case still renders no link and shows no error (nothing failed — the doc simply is not bundled).
- [ ] The success path is unchanged.
- [ ] Changes recorded under `## [Unreleased]` in `CHANGELOG.md`.
