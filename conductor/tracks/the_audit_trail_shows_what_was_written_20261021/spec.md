# Feature Specification: The audit trail shows what was written

## Overview

The reader of a runtime session's event log invents data in two ways, both in
`dfs/core/_case_runtime.py` (scan finding F-7 in `SCAN_REPORT_Dfs_20261021.md`
§6, plus the principal maintainer's unique finding in §7):

1. **An unparseable line becomes an event that happened now.** Line 139 catches the
   `json.loads` failure and substitutes
   `{"timestamp_utc": _utc_now(), "event_type": "raw", "message": line}`. A corrupted or
   half-written row is therefore presented with a fresh timestamp that sorts to the end of
   the timeline, and `event_type: "raw"` is the only hint that nothing was logged at that
   moment. The line number is lost too: `cursor` is the index of the selected slice, not a
   property of the substituted record.
2. **An unreadable store reads as an empty one.** Line 133 returns `[]` on `OSError`
   (permissions, a vanished file, a path that stopped being a file). The caller cannot tell
   "this session logged nothing" from "I could not read this session's log".

The module already states the rule these two breaks. `_runtime_session_log_status`
(line 91) documents that "a synthetic error event in the stream is indistinguishable from
one the runtime wrote (case-bundle hardening R1/R2)" and returns the verdict beside the
events rather than inside them. The verdict it returns, however, is `ok` whenever the path
exists — it never attempts the read that fails at line 132 — and the event builder never
consults it. `kokertechdfs/auth_log.py` shows the target shape: `AuthLogRead.status`
(`ok` / `failed` / `missing` / `unreadable`) with `broken_at` naming the index where
verification stopped.

## Goals

- A line that cannot be parsed is reported as unparsed, carrying its original text and its
  1-based line number, and carrying no timestamp the reader did not observe.
- A log that cannot be read yields a status that says so, so no caller can report an empty
  trail when the file was merely unreadable.
- A well-formed log keeps returning exactly the events it returns today — same cursor
  numbering, same order, same payloads.

## Scope

**In:** `_runtime_session_events`, `_runtime_session_log_status` and their callers in
`dfs/core/_case_runtime.py`; the tests that cover them.

**Out:** the auth trail (`kokertechdfs/auth_log.py`), which already has the verdict shape
this track copies; how events are written (`_append_runtime_event` and the runtime
writers); the decision about whether a GUI surface should render the new status — that
belongs to `the_record_verdict_must_reach_every_surface_20261021`.

## Acceptance Criteria

- [ ] A line that is not valid JSON yields an event of `event_type: "unparsed"` whose
      `timestamp_utc` is `None` (absent or explicitly null, never `_utc_now()`), whose
      `message` is the original line verbatim, and which names the 1-based index of that
      line within the file.
- [ ] A log path that exists but cannot be read yields a status other than `ok` (an
      `unreadable` state, or `failed` with the `OSError` text) instead of an empty list
      with `status: ok`.
- [ ] A log that cannot be resolved or does not exist keeps its current
      `unavailable` / `empty` verdicts, unchanged.
- [ ] A well-formed log returns the same events under the same cursors as before this
      change, and `event_stream.returned_count` / `has_more` are unaffected.
- [ ] The status is available to the caller beside the events, not encoded as a synthetic
      event inside them.
- [ ] Regression tests cover: one truncated JSON line among valid lines; a directory where
      the log file is expected; a missing log; a valid log.

## Verification

```
.venv/Scripts/python.exe -m pytest tests/unit -k "runtime or event_chain" -q
```

Specific assertions to add: `timestamp_utc is None` on the unparsed record; `status != "ok"`
for the unreadable file; identical `[event["event"] for event in events]` before and after
the change for a valid log fixture.
