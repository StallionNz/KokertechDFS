# Implementation Plan: Disclose the network-analysis slice

**Track:** disclose_the_network_analysis_slice_20261108
**Source finding:** F-16 in SCAN_REPORT_Dfs_20261105.md

## Phase 1: Red tests — the rollup describes the page

- [x] Task: Register six traffic analyses in a case and assert the rollup counts and sums
      all six. Observed failing: `analysis_count == 5` and `request_count == 60` on the
      sliced rollup.
- [x] Task: Render the executive report for that case and assert `showing 5 of 6 analyses`
      is printed, with a control case under the cap that prints no such sentence. Observed
      failing: the sentence was absent — the page said nothing about the five-card cap —
      while the under-cap control already passed.
- [x] Task: Register six APK packages (distinct package names, so the merge keeps them
      separate) and assert `apk_summary.package_count == 6` with one hidden. Observed
      failing: no `apk_summary` in the context; the merge keys on the payload's top-level
      `package`, not on `manifest.package`.
- [x] Task: Make the sixth traffic analysis carry a recorded parse failure and assert the
      acquisition section names it, so the cap cannot hide an unreadable capture. Observed
      failing: `failed_total == 5` — the sixth source was invisible.

## Phase 2: Separate the page from the population

- [x] Task: Have `_traffic_sections` return the display list and the full list, and compute
      `analysis_count`, the four sums and `total_packets` over the full list.
- [x] Task: Add `analysis_shown`, `analysis_hidden_count` and `analyses_truncated` to the
      summary beside the totals.
- [x] Task: Stop slicing inside `_apk_analyses`; slice in `build_report_context` and add
      `apk_summary` with the same four fields.
- [x] Task: Pass the full lists to `summarize_acquisition`, and check every other reader of
      `traffic_analyses` / `apk_analyses` for an assumption that it is the whole set. The
      only readers outside `context.py` are the executive template's two loops and the
      technical template's CSV export, which serialises the display list by design.

## Phase 3: Say where the cards stop

- [x] Task: Print `showing N of M analyses (X beyond the display cap)` under the traffic
      heading and the APK equivalent, only when the page is short.
- [x] Task: Add `apk_summary` to `html_report._prepare_context`'s defaults so a caller that
      supplies its own context does not have to.

## Phase 4: Verify

- [x] Task: Run `./.venv/Scripts/python.exe -m pytest tests/unit/test_reporting_html.py
      tests/unit/test_network_parser_status.py -q`, then `tests/gui`, then `ruff check`,
      `ruff format --check` and `ty check`. Observed: 97 passed across the three unit
      files, `tests/gui` exit 0, and ruff, `ruff format --check` and `ty` exit 0 on the
      two changed modules and the test file.
- [x] Task: Run `scripts/check_track_registry.py`, `scripts/check_doc_paths.py` and
      `scripts/gen_repo_graph_map.py --check`. Observed: citations ok, the registry
      agrees with the plans, and the graph map was regenerated after the edits.
## Phase 5: The CSV exports the population (R5, added on request)

- [x] Task: Assert a six-analysis case's `report_export_data["traffic_analyses"]` holds
      six rows. Observed failing: five — the payload was built from the display list.
- [x] Task: Assert the technical report carries the `network-traffic` download button and
      lists every analysis. Observed failing: no such button, and the CSV builder it
      dispatched was unreachable — no button called `downloadCsv('network-traffic')`.
- [x] Task: Assert the CSV row builder names `status` and `error`, so a capture that failed
      to parse is not exported as an empty one. Observed failing: neither column existed.
- [x] Task: Return `all_traffic_analyses` from `build_report_context`, default it in
      `_prepare_context` (a caller supplying only the slice keeps its slice), and build the
      export payload from it. Cap the AI summary prompt at 20 analyses in both templates.
- [x] Task: Run `pytest tests/unit/test_reporting_html.py tests/unit/test_network_parser_status.py`
      `tests/unit/test_report_partial_acquisition.py tests/unit/test_reporting_templates.py`
      `tests/unit/test_report_cli.py -q`, then `ruff check`, `ruff format --check` and
      `ty check` on the changed files.

## Phase 6: The APK packages export too (R6, added on request)

- [x] Task: Assert a six-package case's `report_export_data["apk_analysis_rows"]` holds
      all six. Observed failing: `KeyError: 'apk_analysis_rows'` — no export existed.
- [x] Task: Assert one row carries the figures the card shows: risk level and score,
      permission score, exported components, manifest flags, signing verdict, findings.
- [x] Task: Assert the technical report renders the `apk-analyses` button with six package
      rows. Observed failing: neither existed.
- [x] Task: Flatten each merged package in `context._apk_csv_row` (the card payload is what
      the cap exists to keep off the page), return `apk_analysis_rows` from
      `build_report_context`, default and export it in `_prepare_context`, and add the
      **APK Analyses** card, builder and dispatch to the technical template.
- [x] Task: Correct `docs/USER_MANUAL.md` §4.6, which had just said the APK section has no
      CSV export.

- [ ] Task: Conductor - User Manual Verification 'Disclose the network-analysis slice'
      (Protocol in workflow.md)

## Risks

- The templates carry string assertions across `tests/unit/test_reporting_html.py`; the new
  sentence is added beside the heading rather than replacing one, so existing assertions
  keep matching.
- `analysis_count` changes meaning from "shown" to "total" under an unchanged key. All
  in-tree readers were checked; a downstream consumer reading it as a page size sees a
  larger number, which is what the key always claimed.
- The APK slice happens after a merge by package, so the cap counts packages, not
  artifacts; the summary says `package_count` rather than reusing the traffic wording.
