# Feature Specification: Disclose every cap the analyses apply

## Overview

Five analyses stop at a ceiling and publish the ceiling as if it were the count.
ALEAPP's `_query_table` issues `LIMIT 500` and the artifact's `record_count` is
`len(normalized)` (`dfs/modules/forensics/aleapp_compat.py:131`, `:116`), so a
50,000-row SMS table reports 500 as its size. Carving stops at `max_matches`
(`dfs/modules/forensics/carving.py:85`) with no cap flag, and reports byte totals
taken from the main input reader (`:87-89`) while it also scans the sidecars.
The timeline stops its undated list at 20 rows (`dfs/modules/forensics/timeline.py:340`)
and reports that sample as `undated_item_count` (`:261`). The HTTP extraction
returns `requests[:200]` and `responses[:120]` (`dfs/modules/network/_pcap_http.py:59,84`).

Two surfaces repeat the same defect. The report's evidence inventory renders
`evidence_inventory[:100]` under a fixed heading and exports the rendered table
as CSV (`dfs/templates/technical_report.html:247`, `:265`, `:250`; the executive
template at `dfs/templates/executive_report.html:505`, `:533`, `:507`), so an
exhibit list silently stops at 100 rows. The Rust TUI's context pane prints
`- SQLite tables:` and `- Timeline events:` from the shown counts without reading
`truncated`/`hidden_count` (`dfs-tui/src/app/results/forensics_context.rs:10`,
`:26`), and its test pins the bare form at `dfs-tui/src/app/tests/result_view.rs:349`.

The Python callback already does this correctly — `SQLite tables: showing N of M
(N omitted by the table cap)` — which is the wording the rest should follow.

## Goals

- Make every capped analysis report the cap it reached and how many items it hid.
- Render `showing N of M` where a human reads the number, on the CLI, the Python
  TUI callback, the Rust TUI pane and the report.
- Export the report's CSV from the full inventory rather than the truncated page.

## Scope

**In:** `dfs/modules/forensics/aleapp_compat.py`, `dfs/modules/forensics/carving.py`,
`dfs/modules/forensics/timeline.py`, `dfs/modules/network/_pcap_http.py`, the two
live report templates and their CSV builder, and
`dfs-tui/src/app/results/forensics_context.rs` with its test.

**Out:** raising any ceiling, the recovery module (it already reports
`fragment_cap_reached` and is the pattern to copy), and the legacy templates
`dfs/templates/technical.html` and `executive.html`, which nothing loads.

## Acceptance criteria

- [ ] ALEAPP reports `record_count`, `truncated` and `hidden_count` from a read of
      `limit + 1` rows.
- [ ] `carve_deleted_files` reports `max_matches`, `cap_reached` and its byte
      totals over every source it scanned, sidecars included.
- [ ] `undated_item_count` is the true count, with `undated_truncated` true when
      the sample stopped short of it.
- [ ] The HTTP summary states the total and the number omitted by each cap.
- [ ] The report renders `showing N of M entries` and its CSV contains every
      artifact the context holds.
- [ ] The Rust pane prints `showing N of M` for both tables and timeline when the
      payload says the analysis was capped, with a test for each.
