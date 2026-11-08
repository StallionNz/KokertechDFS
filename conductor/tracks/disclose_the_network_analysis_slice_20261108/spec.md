# Feature Specification: Disclose the network-analysis slice

## Overview

`_traffic_sections` caps the traffic analyses it returns at five and then computes the
rollup from the capped list:

- `dfs/modules/reporting/context.py:419` — `_TRAFFIC_ANALYSIS_LIMIT = 5`
- `:617` — `analyses = analyses[:_TRAFFIC_ANALYSIS_LIMIT]`
- `:619-631` — `analysis_count`, `request_count`, `response_count`, `host_count`,
  `tls_server_name_count` and `total_packets` are summed from `analyses` **after** the
  slice

A case with twenty capture analyses therefore reports `analysis_count: 5` and totals that
describe five of them, under keys no reader can tell apart from case-wide figures. There is
no `truncated` flag and no hidden count beside them, so a reader has no signal that a cap
exists — while `sqlite_analyzer` reports `showing 200 of 205` for the same kind of ceiling.
The APK section slices identically (`:933`, `return analyses[:_APK_LIMIT]`).

Two consequences beyond the numbers:

- The report's executive template loops `traffic_analyses` (`dfs/templates/executive_report.html:1072`)
  and `apk_analyses` (`:1253`) with a plain heading, so the page shows five cards and says
  nothing about the rest.
- `summarize_acquisition` (`context.py:166-173`) is given the sliced lists, so a parse
  failure recorded in the sixth analysis is absent from the acquisition-completeness
  section — the same "failed reads must be visible" rule the 2026-10-31 track established,
  applied to a list that had already been shortened.

This is finding F-16 in `SCAN_REPORT_Dfs_20261105.md` (§6 Pass A, §8.4 rank 22).

`SCAN_REPORT_Dfs_20261105.md` §9 advises extending the open
`disclose_every_forensics_cap` track rather than creating a new one. That track's plan
carries 19 unticked tasks and its own manual checkpoint, and `scripts/check_track_registry.py`
derives a set's state from a plan's checkboxes: a plan with some phases ticked and others
untouched is `in progress`, which no heading claim can express, while `open of N` is
reserved by `conductor/tool_use_rules.md:8` for sets with no human gate. Landing this one
phase inside that plan would therefore either leave the registry unable to state the set's
state or require ticking work nobody did. It is filed as its own track, and the cap track
stays the owner of the five ceilings it lists.

## Goals

- The traffic and APK rollups count and sum every analysis the case holds, and say so when
  the page shows fewer.
- A parse failure in an analysis beyond the display cap still reaches the
  acquisition-completeness section.
- The report says `showing N of M` where the cards stop.

## Scope

**In:** `dfs/modules/reporting/context.py` (`_traffic_sections`, `_apk_analyses`,
`build_report_context`), `dfs/modules/reporting/html_report.py` (the export payload),
`dfs/templates/executive_report.html` (the two section headings and the CSV row),
`dfs/templates/technical_report.html` (the traffic CSV, added on request after this track
landed — see R5), and `tests/unit/test_reporting_html.py`.

**Out:** raising either cap; the five ceilings the open cap track owns (ALEAPP, carving,
timeline, HTTP extraction, the 100-row inventory); an APK CSV in the executive report (the
technical report is the surface that carries it, per R6).

## Requirements

- **R1 (F-16a):** the traffic rollup's counts and sums describe every parsed analysis; the
  display list is a separate value. `analysis_count` becomes the true count, and
  `analysis_shown` / `analysis_hidden_count` / `analyses_truncated` sit beside it.
- **R2 (F-16b):** `summarize_acquisition` receives every analysis, not the page.
- **R3 (F-16c):** the APK rollup follows the same shape: `apk_summary` with
  `package_count` / `package_shown` / `package_hidden_count` / `packages_truncated`, and
  acquisition receives every merged package.
- **R4 (F-16d):** the executive report prints `showing 5 of 20 analyses (15 beyond the
  display cap)` and the APK equivalent when the page is short, and nothing when it is not.
- **R5 (added on request):** the CSV a report offers serialises the population, not the
  page. `report_export_data["traffic_analyses"]` carries every analysis, a caller that
  supplies only the slice still gets its slice, the technical report lists all analyses and
  offers them as `network-traffic` CSV, and each CSV row carries `status` and `error` so a
  capture that failed to parse is not exported as an empty one.
- **R6 (added on request):** the APK section exports every merged package too.
  `build_report_context` returns `apk_analysis_rows`, one flat row per package (risk level
  and score, permission score, permissions, manifest flags, exported components, findings,
  YARA matches, signing verdict, contributing artifacts); the export payload carries them
  under the same key; the technical report lists them and offers an `apk-analyses` CSV. The
  rows are flattened in Python because the card payloads — manifest, findings, string
  previews — are exactly what the display cap exists to keep off the page.

## Acceptance criteria

- [x] A case with six traffic analyses reports `analysis_count == 6`,
  `request_count == 72`, `analyses_truncated is True`, `analysis_shown == 5`,
  `analysis_hidden_count == 1`, and lists five cards. It failed first with
  `analysis_count == 5` and `request_count == 60`.
- [x] The rendered executive report contains `showing 5 of 6 analyses`, and a case under
  the cap contains no such sentence.
- [x] Six APK packages report `apk_summary.package_count == 6` with one hidden, and the
  page lists five.
- [x] A sixth analysis whose payload records a parse failure appears in
  `acquisition["failures"]`, so the completeness section is not short by the same cap.
- [x] `./.venv/Scripts/python.exe -m pytest tests/unit/test_reporting_html.py
  tests/unit/test_network_parser_status.py -q` and `tests/gui` are green, with
  `ruff check`, `ruff format --check` and `ty check` at exit 0.
- [x] `CHANGELOG.md` `## [Unreleased]` records the change.
- [x] R5: a six-analysis case's `report_export_data["traffic_analyses"]` holds six rows
  (failed first with five), the technical report renders the `network-traffic` download
  button and six analysis rows (failed first with neither), and the CSV builder names
  `status` and `error` (failed first).
- [x] R6: a six-package case's `report_export_data["apk_analysis_rows"]` holds six rows
  (failed first with a `KeyError`), one row carries the scores and flags the card shows,
  and the technical report renders the `apk-analyses` button with six package rows (failed
  first with neither).

## Limitations recorded

- The five ceilings named by `disclose_every_forensics_cap` are untouched; this track only
  makes the two report slices honest about themselves.
- R5 embeds every analysis payload in the exported HTML. The report already embeds the
  whole evidence inventory and finding list unbounded, so this follows that precedent; a
  case with hundreds of captures will produce a correspondingly large page.
- R6 deliberately does not do the same for APK: those card payloads are the heaviest thing
  in the report, so the export carries flat rows and a download therefore has the summary
  columns, not the full manifest or finding text. An examiner who needs that text runs the
  per-package `dfs apk` commands, as the user manual says.
- `analysis_count` keeps its name and changes meaning from "shown" to "total". Every
  in-tree reader was checked; a third-party consumer that read it as a page size would now
  see a larger number, which is the number it always claimed to be.
