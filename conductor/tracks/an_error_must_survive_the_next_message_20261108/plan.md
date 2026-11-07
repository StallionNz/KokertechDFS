# Implementation Plan: A failure must survive the next message

**Track:** an_error_must_survive_the_next_message_20261108
**Source finding:** F-24 and F-25 in SCAN_REPORT_Dfs_20261105.md

## Phase 1: Red tests — the slot and the swallow

- [x] Task: Write `tests/gui/test_status_bar_error_slot.py` with the `gui` marker. Set a
      durable error, then a message, and assert the error text, its colour and the
      `Error message` accessible name survive. It must fail today, where the message wins.
      — `test_an_error_survives_the_next_message`, red first with
      `AssertionError: a message replaced a durable failure`
      (`'Screenshot running…' == 'Screenshot failed: no device attached'`).
- [x] Task: Add the controls the precedence rule implies: a message still replaces a
      message, a second error replaces the first, and `set_error("")` returns the bar to
      accepting messages. They must pass before and after, so the rule cannot be
      implemented as "drop every message". — `test_a_message_still_replaces_a_message`,
      `test_another_error_replaces_an_error`, `test_an_error_is_dismissed_explicitly` and
      `test_a_temporary_error_releases_the_slot_when_it_expires`; all four passed against
      the unfixed bar, which is what makes them controls rather than restatements.
- [x] Task: Add a test that a failed engine load reaches the window: drive
      `kokertechdfs.launcher.main` with `make_app_context` raising (the
      `TestCatalogPollStops` harness), and assert the catalog still applies once and the
      status line reads `Engine unavailable: <reason>`. It must fail today with an empty
      label. — `TestEngineLoadFailure::test_a_failed_engine_load_is_named_in_the_window`,
      red first with `an empty grid was the whole diagnosis: 'Loaded 0 modules'` — worse
      than the finding said: the apply step announced a *success* over the failure.

## Phase 2: Give the error precedence

- [x] Task: Track whether an error owns the slot in `StatusBar`, and make `set_message`
      return without touching the label, the style or the timer while it does. State the
      choice — dropped, not queued — in the docstring, because a queue is the obvious
      alternative and the wrong one here. — `StatusBar._error_showing`, documented on
      `set_message`; the busy indicator is a separate label, so an action still shows it
      is running while the failure holds the message slot.
- [x] Task: Keep the release paths explicit: another `set_error` replaces, `set_error("")`
      dismisses, and `_clear_message` (the timer) releases. Rename nothing: `_msg_label` is
      read by `tests/gui/test_launch.py:515`, which pins the colour and stays valid. —
      `_release_error()` is the one path all three share; `test_set_error_uses_error_color`
      passes unchanged.
- [x] Task: Set the accessible name to `Error message` while an error shows and back to
      `Status message` when the slot is released, so the label announces what it is. — Set
      in `set_error`, restored in `_release_error`; `test_accessible_names_present` still
      pins the default.

## Phase 3: Name a failed engine load

- [x] Task: Carry the reason out of `_load_catalog` (`kokertechdfs/launcher.py:180-183`)
      as `catalog_error` beside the empty module list, and log it with `log.exception` so
      the traceback is not reduced to a message. — A `catalog_error` local, set in the
      `except` and read by `_check_catalog`; `log.exception` replaces `log.error`.
- [x] Task: Add `MainWindow.report_engine_failure(message)` — a durable `set_error` naming
      the engine plus a log line — and call it from the launcher's apply step when the
      catalog carries the reason. The catalog is still applied, because the window must
      appear. — `MainWindow.report_engine_failure` sets
      `Engine unavailable: <reason>` at `duration_ms=0`; the logging half is the launcher's
      `log.exception`, because this module has no logger of its own and one line does not
      justify adding one.
- [x] Task: Check every other reader of `load_catalog()`'s return value for a `catalog_error`
      key it would misread, and name the file here when one exists. — None, because the
      reason never enters the catalog dict: it travels as a launcher local, so
      `_sanitize_catalog` and every reader of the returned mapping see exactly the shape
      they did before. Nothing changed outside `kokertechdfs/launcher.py` and
      `kokertechdfs/ui/main_window.py`.

## Phase 4: Verify

- [x] Task: Run `./.venv/Scripts/python.exe -m pytest tests/gui -q` and the two changed
      modules on their own, then `ruff check`, `ruff format --check` and `ty check`. —
      `tests/gui`: 443 passed, exit 0. The two files alone: 37 passed, exit 0.
      `ruff check`, `ruff format --check` (338 files) and `ty check` exit 0.
- [x] Task: Run `scripts/check_track_registry.py` and `scripts/check_doc_paths.py`. —
      Registry: 19 active, 98 archived, counts agree, exit 0. Document citations: ok,
      exit 0.
- [ ] Task: Conductor - User Manual Verification 'A failure must survive the next message'
      (Protocol in workflow.md)

## Risks

- The label is shared with the "running…" indicator written on every quick-action start, so
  a regression here hides the only per-action progress text. The busy indicator is a
  separate label and must stay the thing that says an action is running.
- Dropping messages while an error shows could hide a genuinely newer failure; that is why
  R2 permits another error to replace it.
- `launcher.main` builds a real window; the failing-bridge test must quit on the catalog
  being applied, not on a fixed deadline, or it measures the machine. It quits 200 ms after
  the apply, with a 20 s hard stop.
- `tests/gui/test_launch.py` asserts the error *colour* through `_msg_label`; moving errors
  to a second label would break it for a reason unrelated to the finding, which is why this
  track takes the precedence rule the scan offers as the alternative.
