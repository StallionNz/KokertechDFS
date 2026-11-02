# Feature Specification: A forensics parse failure must not read as absent evidence

## Overview

`dfs/modules/forensics/_artifact_registry.py:177` catches the exceptions a parser
raises and returns `[]`, and `iter_registered_artifacts` at `:100` then skips an
empty record list. A truncated `sms.json`, an accounts file with one bad byte or
an XML export that is not valid XML therefore vanishes from the report, and
`artifact_count` reads as "this device held no SMS" — the one confusion this
product exists to prevent. Two other ceilings are equally silent: the 40-item
caps at `:144` and the 1 MB skip at `:216`.

The timeline has the same shape one level up. `dfs/modules/forensics/_timeline_helpers.py:143`
swallows a `case_manifest.json` read failure and returns an empty source list, so
a corrupt manifest produces a zero-event timeline that looks like a device with
no dated activity; `dfs/modules/forensics/timeline.py:201` lets one artifact's
`JSONDecodeError` escape and destroy the whole report instead of naming the one
source that could not be read.

## Goals

- Give the artifact registry a per-file outcome, so `ok`, `empty` and `failed`
  are three things a caller can tell apart.
- Report the scan's item caps and size skips in the summary and on the surfaces
  that print the counts.
- Make the timeline name a failed source and its reason, and isolate one corrupt
  payload from the sources that parsed.

## Scope

**In:** `dfs/modules/forensics/_artifact_registry.py`, `dfs/modules/forensics/timeline.py`,
`dfs/modules/forensics/_timeline_helpers.py`, the `summary`/report shape they
produce, and the CLI and TUI renderers that print the counts.

**Out:** the individual parsers (they already return structured results), the
case store and manifest format, and the report templates.

## Acceptance criteria

- [x] A truncated artifact beside a valid one produces `summary["failed_files"]`
      naming the truncated file, and the artifact count no longer reads as a
      complete scan. Pinned by
      `test_parse_report_names_a_broken_registered_file` and
      `test_a_broken_sibling_file_is_reported_after_a_readable_one`.
- [x] `summary` carries `truncated_scan` when a cap or size skip dropped a file,
      and names the cap that was reached. Pinned by
      `test_parse_report_discloses_dropped_app_data_and_oversize_files`, with
      `test_parse_report_does_not_call_an_exact_cap_truncated` as the control.
- [x] `discover_case_timeline_sources` returns `(sources, error)`; a corrupt
      manifest puts `manifest_error` in the report rather than yielding
      `event_count: 0`. Pinned in `tests/unit/test_forensics_timeline.py`.
- [x] Each timeline source row carries a `status` (`ok` / `empty` / `failed`) and
      an `error`, and one unparsable payload does not zero the other sources.
      Pinned by the timeline source-status regressions in
      `tests/unit/test_forensics_timeline.py`.
- [x] The CLI and the TUI callback print the failed count beside the artifact
      count, so a reader sees the shortfall without opening the JSON. Pinned by
      `test_parse_surfaces_report_failed_files_and_caps` and
      `test_timeline_surfaces_an_incomplete_parse_report`.
