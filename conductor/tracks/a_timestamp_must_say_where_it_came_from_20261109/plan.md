# Implementation Plan: A timestamp must say where it came from

**Track:** a_timestamp_must_say_where_it_came_from_20261109
**Source finding:** F-2 in SCAN_REPORT_Dfs_20261105.md (rank 13 of §8.4)

## Phase 1: Red tests — an untimed record is not dated by its copy

- [x] Task: `wifi_history.json` with one untimed record; assert `event_count == 0`,
      `undated_item_count == 1` and `sources[0]["undated_count"] == 1`. Observed failing:
      one event, dated by the JSON copy's mtime, beside the undated item.
- [x] Task: `media.json` with `{"path": "/sdcard/photo.jpg"}`; assert no event and one
      undated item. Observed failing: one event from the copy's mtime.
- [x] Task: `media.json` with `IMG_20240203_040506.jpg`; assert one event with
      `ts_source == "filename"` and `ts_ms` at 2024-02-03T04:05:06Z. Observed failing:
      `KeyError: 'ts_source'`.
- [x] Task: An SMS record with `date_ms`; assert `ts_source == "observed"`. Observed
      failing: `KeyError: 'ts_source'`.
- [x] Task: A mixed case; assert `summary["ts_source_counts"]` and `inferred_ts_count`.
      Observed failing: neither key exists.
- [x] Task: `dfs forensics timeline --media <file>` and the TUI `forensics.timeline`
      message name the inferred count. Observed failing: neither surface says it.

## Phase 2: Stop inventing, name what is inferred

- [x] Task: Remove `fallback_ts_ms` from `_event_for_record`, the two helpers that thread it
      and the four family branches; delete `fallback_file_ts_ms` and its import.
- [x] Task: Add `ts_source` to `TimelineEvent`, set `"filename"` where
      `media_filename_ts_ms` supplies the time, and let every other event default to
      `"observed"`.
- [x] Task: Count the sources in `summary` and print one sentence on the CLI and TUI
      surfaces when any time was inferred.

## Phase 3: Verify

- [x] Task: `./.venv/Scripts/python.exe -m pytest tests/unit/test_forensics_timeline.py
      tests/unit/test_timeline_phase4.py tests/unit/test_forensics_phase2.py
      tests/unit/test_forensics_cli_commands.py tests/unit/test_tui_callback_case_flows.py
      tests/unit/test_forensics_aleapp_detection.py -q`, then `ruff check`,
      `ruff format --check` and `ty check` on the changed modules and the new test file.
- [x] Task: `scripts/check_track_registry.py`, `scripts/check_doc_paths.py` and
      `scripts/gen_repo_graph_map.py --check` exit 0; `CHANGELOG.md` records the change.
- [ ] Task: Conductor - User Manual Verification 'A timestamp must say where it came from'
      (Protocol in workflow.md)

## Risks

- Every timeline built from a dump with untimed media, location, Wi-Fi or Bluetooth records
  loses events and gains undated items. That is the finding: the events were the copy's
  mtime, and `undated_item_count` now accounts for them once.
- `TimelineEvent` gains a field, so `dataclasses.asdict` output grows one key per event.
  Both surfaces serialise the payload; no template reads a fixed key set.
- The undated sample is still capped at 20 rows per family and 40 in the payload, with
  `undated_truncated` naming the shortfall — unchanged here, and now the place where these
  records are reached from.
