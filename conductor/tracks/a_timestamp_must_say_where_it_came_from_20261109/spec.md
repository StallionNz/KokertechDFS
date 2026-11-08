# Feature Specification: A timestamp must say where it came from

## Overview

`build_timeline_report` (`dfs/modules/forensics/timeline.py:107`) dated four families from
the mtime of the JSON copy the timeline reads. It passed
`fallback_ts_ms=fallback_file_ts_ms(path)` into `_event_for_record` (`timeline.py:420`),
and that helper — removed by this track — returned `path.stat().st_mtime * 1000`: the mtime
of `media.json`, `location.json`, `wifi_history.json` or `bluetooth.json` inside the case,
which is the time that file was written there. It was used when the record itself carried
no time: media (after trying the file name), location, Wi-Fi history and Bluetooth.

The consequence is invented evidence in the time dimension. An untimed record sorted as the
newest observation in the case, and `TimelineEvent` (`timeline.py:29-40`) had no field
saying the time was inferred, so `dfs forensics timeline` and the TUI payload could not
distinguish it from a record that carried its own time. It was also counted twice:
`_undated_rows_for_family` (`timeline.py:355`) reads the same record with no fallback, so
the record appeared in `undated_items` **and** as a dated event. `undated_item_count` said 1
while `event_count` said 1 for one record.

This is finding F-2 in `SCAN_REPORT_Dfs_20261105.md` (rank 13). The scan offers two
remedies — drop the fallback, or keep it and add `ts_source`. This track does both halves
that are needed for each to be honest: the case copy's mtime is never a time (drop it), and
the one inference that survives — a media time parsed out of the evidence's own file name —
is named on the event.

## Goals

- No timeline event is dated by the mtime of the file the timeline reads.
- A record with no time of its own is in `undated_items`, counted once.
- Every event says whether its time was observed or inferred, and the one inferred kind is
  named.

## Scope

**In:** `TimelineEvent`, `_event_for_record`, `_timeline_events_for_family`,
`_timeline_rows_from_payload` and `build_timeline_report` in
`dfs/modules/forensics/timeline.py`; `fallback_file_ts_ms` in `_timeline_helpers.py`; the
timeline sentence in `dfs_headless_cli/forensics.py` and the timeline message in
`dfs_headless_cli/_tui_callback_forensics.py`.

**Out:** `media_filename_ts_ms` (kept, now labelled); the undated per-family sample cap of
20; the report templates, which render no timeline events; `since`/`until` windowing and
the event caps.

## Requirements

- **R1:** the mtime fallback is gone from all four families, and `fallback_file_ts_ms` is
  removed rather than left as an unused helper.
- **R2:** `TimelineEvent` carries `ts_source`, `"observed"` by default and `"filename"` when
  a media event's time came from `media_filename_ts_ms`.
- **R3:** `summary` carries `ts_source_counts` and `inferred_ts_count`, and both timeline
  surfaces print one sentence naming how many times were inferred when any were.

## Acceptance criteria

- [ ] `wifi_history.json` with one record and no time yields `event_count == 0`,
  `undated_item_count == 1`, `sources[0]["undated_count"] == 1`. Fails today with
  `event_count == 1` and the copy's mtime.
- [ ] `media.json` with `{"path": "/sdcard/photo.jpg"}` yields no event and one undated item.
  Fails today with one event.
- [ ] `media.json` with `IMG_20240203_040506.jpg` yields one event whose `ts_source` is
  `"filename"` and whose `ts_ms` is `2024-02-03T04:05:06Z`. Fails today with no
  `ts_source` key.
- [ ] A record carrying its own time yields `ts_source == "observed"`.
- [ ] `summary["ts_source_counts"] == {"observed": 1, "filename": 1}` and
  `inferred_ts_count == 1` for that mixed case; `0` for an all-observed case.
- [ ] `dfs forensics timeline --media <file>` prints the inferred sentence, and the TUI
  `forensics.timeline` message carries it.
- [ ] `tests/unit/test_forensics_timeline.py`, `test_timeline_phase4.py`,
  `test_forensics_phase2.py`, `test_forensics_cli_commands.py` and
  `test_tui_callback_case_flows.py` are green.
- [ ] `CHANGELOG.md` under `## [Unreleased]` records the change.

## Decision recorded

**Drop the mtime; label the file name.** Keeping `file_mtime` with a label was the other
option the scan offered, and it would leave the misleading part in place: a record ordered
among the case's newest events on the strength of when a JSON file was written. The
record's absence of a time is information the timeline already reports through
`undated_items`, `undated_item_count` and its truncation fields, so nothing is lost by
moving it there. The media file name is different: it is the evidence's own metadata, so it
is kept and named `ts_source: "filename"` rather than dropped, which would trade invented
precision for a false gap.
