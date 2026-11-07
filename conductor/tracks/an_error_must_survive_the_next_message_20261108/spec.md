# Feature Specification: A failure must survive the next message

## Overview

The status bar has one label for two kinds of news. `StatusBar.set_message` and
`StatusBar.set_error` both write `self._msg_label` and both stop the same timer
(`kokertechdfs/ui/status_bar.py:197-211`), and `set_message` always re-applies the accent
style, so it also clears the error colour.

The 2026-10-31 fix made a failed quick action durable — `_on_quick_action_result` calls
`set_error(..., duration_ms=0)` and says in its comment that "a failure stays until
something replaces it" (`kokertechdfs/ui/main_window.py:1033-1038`). The next announcement
does exactly that: every action start writes `set_message("<action> running…", duration_ms=0)`
(`:1012`), and the shell writes "Loaded N modules", "Case opened" and similar on the same
slot. The examiner who looks back at the screen after a failure sees a message where the
error was, so the record of a broken action lives only as long as nobody else speaks.

`tests/gui/test_launch.py:515` pins the error colour and nothing pins survival, which is
why the single-slot design passed review on 2026-10-31.

The same slot is the only place the GUI can report a failure that no action owns, and there
is no such report at all for startup: `_load_catalog` catches every exception, logs it and
applies `catalog = {"modules": []}` with `callback = None`
(`kokertechdfs/launcher.py:180-183`). A broken install — no native extension, an unreadable
config, a failed engine import — therefore presents as a product with no modules, no
dialog and no message, and every action then answers `Engine callback unavailable`
(`kokertechdfs/ui/main_window.py:1048`), which reads as a broken action rather than a
broken install. In the windowed frozen build there may be no console to carry the
traceback.

These are findings F-24 and F-25 in `SCAN_REPORT_Dfs_20261105.md` (§6 Pass A, §8.4 ranks 21
and 25). F-25 is in this spec because the error slot is what makes a startup failure
visible: fixing the swallow without a durable surface would put the sentence on the same
label that the next "Loaded 12 modules" wipes.

## Goals

- A shown failure stays readable until an examiner dismisses it, it times out, or another
  failure replaces it — a success message cannot erase it.
- A failed engine load names itself in the window instead of presenting an empty grid.

## Scope

**In:** `kokertechdfs/ui/status_bar.py` (`set_message`, `set_error`, `_clear_message`),
`kokertechdfs/launcher.py` (`_load_catalog` and the apply step) and a
`MainWindow.report_engine_failure` method; tests in `tests/gui/`.

**Out:** the status bar's other labels (device, case, record, badges, busy, shortcuts);
the export and report flows that write those labels; a startup log *file* (this package has
no application log sink — `kokertechdfs/auth_log.py` is the case audit trail, not a
process log) — recorded as a limitation; and F-24's larger sibling, giving every quick
action its own transcript.

## Requirements

- **R1 (F-24a):** while an error is showing, `set_message` does not replace it. The message
  is dropped, not queued: the operator asked for a status line that cannot silently swap a
  failure for a success, and a queue would replay stale announcements after the error
  clears.
- **R2 (F-24b):** an error is replaced only by another error, by its own `duration_ms`
  elapsing, or by an explicit dismissal — `set_error("")`, which clears the label and
  returns the bar to accepting messages.
- **R3 (F-24c):** the label's accessible name says which of the two it is showing, so a
  screen reader announces an error as an error. The default name stays `Status message`,
  which `test_accessible_names_present` pins.
- **R4 (F-25):** a failed engine load carries its reason out of `_load_catalog` and the
  window says `Engine unavailable: <reason>` as a durable error (R2's `duration_ms=0`),
  with the exception logged at `exception` level so the traceback survives wherever
  logging goes. The empty grid is still applied: the window must appear.

## Acceptance criteria

- [x] A status bar with a durable error, then a message, still shows the error text, the
  error colour and the `Error message` accessible name. It failed on the text
  (`'Screenshot running…' == 'Screenshot failed: no device attached'`). —
  `test_an_error_survives_the_next_message` (2026-11-08).
- [x] A message still replaces a previous message, and an explicit `set_error("")` returns
  the bar to accepting messages (the change must not make the slot write-only). —
  `test_a_message_still_replaces_a_message`, `test_an_error_is_dismissed_explicitly`; both
  passed against the unfixed bar.
- [x] A second error replaces the first, so two failures in a row are both read. —
  `test_another_error_replaces_an_error`.
- [x] `_clear_message` (the timer's path) releases the slot, so a temporary error does not
  suppress messages forever. — `test_a_temporary_error_releases_the_slot_when_it_expires`.
- [x] `kokertechdfs.launcher.main` with `make_app_context` raising applies the catalog once
  and leaves `Engine unavailable: <reason>` on the status line; it failed before the change
  with `Loaded 0 modules` on the label. —
  `TestEngineLoadFailure::test_a_failed_engine_load_is_named_in_the_window` (2026-11-08).
- [x] `./.venv/Scripts/python.exe -m pytest tests/gui` is green, and `ruff check`,
  `ruff format --check` and `ty check` exit 0. — 443 passed, exit 0; all three linters
  exit 0.
- [x] `CHANGELOG.md` `## [Unreleased]` records both user-facing changes. — Under
  `### Fixed` (2026-11-08).

## Limitations recorded

- No application log file exists, so "and a startup log path" from the scan is met only as
  `log.exception` into whatever handler the process has. A frozen windowed build with no
  console may show the sentence and nowhere to read the traceback; that is a logging
  feature, not this track's claim.
- The message that lost the race is discarded rather than shown later. An examiner who
  wants the sequence has the job monitor and the case's audit trail; the status line is a
  summary, not a transcript.
- The bar still carries one error at a time: two failures in a row show the newer one.
