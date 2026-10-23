# Implementation Plan: The audit trail shows what was written

Fixes F-7 from `SCAN_REPORT_Dfs_20261021.md`. One phase. The change is confined to the read side
of one module; the write side, the auth trail and every UI surface are out of scope.

## Phase 1: Unparsed and unreadable are states, not data

- [x] Task: Write the failing tests first, in `tests/unit/test_case_event_chain.py` (or a
      new `test_runtime_event_reader.py` if that file is already carrying too much): a log
      with one truncated line among valid ones asserts an `unparsed` event with
      `timestamp_utc is None` and the file line number; a log path pointing at a directory
      asserts a non-`ok` status rather than `[]`.
- [x] Task: Change the substitution at `dfs/core/_case_runtime.py:139` to
      `{"timestamp_utc": None, "event_type": "unparsed", "error": str(exc),
      "line_number": index + 1, "message": line}`, and leave `cursor` meaning what it means
      today so paging does not shift.
- [x] Task: Make `_runtime_session_log_status` attempt the same read the event builder
      performs, so an `OSError` becomes `{"status": "unreadable", "error": …}` instead of
      `ok`; keep `unavailable` for an unresolvable path and `empty` for an absent file, and
      have `_runtime_session_events` stop swallowing `OSError` into `[]`.
- [x] Task: Re-run the whole `tests/unit` suite and the runtime callbacks
      (`tests/unit/test_tui_callback_case_flows.py`) to confirm a valid log still pages
      identically, then record the verdict in `## [Unreleased]` in `CHANGELOG.md`.
- [ ] Task: Conductor - User Manual Verification 'Phase 1: Unparsed and unreadable are states, not data' (Protocol in workflow.md)

## Verification record (2026-10-21)

Implementation: `dfs/core/_case_runtime.py` — the substitution is now
`event_type: "unparsed"` with `timestamp_utc: None`, the decode error and `line_number`; the
status function opens the log and reads one byte after its existence check, so a directory or a
permission failure returns `unreadable` with the `OSError` text instead of `ok`. `unavailable`
and `empty` keep their meanings. `_runtime_session_events` still returns `[]` for an unreadable
file, but the status beside it now says why rather than claiming the log was read.

Checks run on 2026-10-21, all green:

- `pytest tests/unit/test_runtime_event_reader.py -q` → 6 passed.
- `pytest tests/unit/test_tui_callback_case_flows.py -q` → exit 0 (paging unchanged).
- `pytest tests/unit tests/modules -m "not integration" -q` → exit 0.
- `ruff check .`, `ruff format --check .`, `ty check` → clean.
- Three of the new tests fail against `HEAD`'s `_case_runtime.py` (a fresh timestamp on the
  unparsed row, `ok` for a directory, `ok` for a permission failure), so they pin the defect.

Scope note, closed on 2026-10-22: the status check was an open-and-read-one-byte probe, so a log
that became unreadable mid-file still reported `ok` and then returned fewer events. That residual
case is now fixed — see the record below — and the single-read shape it feared is what the fix
turned out to be.

Manual verification still required: open a session whose log has a half-written line and confirm
the UI shows the row as unparsed with no timestamp rather than as an event at the current time.

## Verification record (2026-10-22) — the probe became the read

`dfs/core/_case_runtime.py` gains `_read_runtime_session_log(case_dir, session)`, which returns
`(verdict, lines)` from exactly one read. `_runtime_session_log_status` returns the verdict half,
`_runtime_session_events` and `_runtime_session_logs_tail` paginate the lines half (they keep their
old signatures and read once themselves when no lines are passed), and
`_runtime_session_detail_payload` calls the reader once so the verdict, the event stream and the
tail all describe the same read. `unreadable` now covers a decode failure as well as an `OSError`;
the decode failure used to escape the reader as a raised exception while the status said `ok`.
`empty` and `unavailable` keep their meanings.

Failing-first evidence: with `dfs/core/_case_runtime.py` restored from `HEAD`,
`pytest tests/unit/test_runtime_event_reader.py` failed 6 of 9 — the three new tests
(`test_a_log_that_fails_partway_is_unreadable_not_ok`,
`test_a_log_that_is_not_utf8_is_unreadable_and_yields_no_events`,
`test_the_details_view_reads_the_log_once`) plus the three from this track's first pass. Restoring
the current file turns all 9 green.

Checks run on 2026-10-22, all green:

- `pytest tests/unit/test_runtime_event_reader.py` → 9 passed.
- `pytest tests/unit/test_runtime_event_reader.py tests/unit/test_case_log_paths.py
  tests/unit/test_tui_callback_case_flows.py` → 26 passed (paging unchanged).
- `pytest tests/unit tests/modules -m "not integration"` → exit 0; `pytest tests/gui` → exit 0.
- `ruff check .`, `ruff format --check .` (648 files), `ty check` → clean.
- End to end through `case_runtime_session_details` in a case outside the repository: a healthy
  three-event session reports `ok` with 3 events; the same log with invalid UTF-8 appended reports
  `unreadable` with `UnicodeDecodeError: ... invalid start byte`, 0 events and an empty tail, and
  nothing is raised.

## Closure record (2026-10-24) — archived

Re-checked against the tree: `_read_runtime_session_log` returns `(verdict, lines)` from one read,
the status is `unreadable` for a directory and for a decode failure, `unparsed` events carry
`timestamp_utc: None` and a 1-based `line_number`, and `unavailable`/`empty` keep their meanings.
`pytest tests/unit/test_runtime_event_reader.py` → 9 passed, exit 0, and the paging suite
(`tests/unit/test_tui_callback_case_flows.py`) is green, so cursors and
`returned_count`/`has_more` are unaffected.

The manual checkpoint stays open: no human has opened a session whose log has a half-written line.
The read and verdict behaviour it asks about is exercised end to end by the tests above; recorded
as an open limitation in `conductor/tracks.md`.
