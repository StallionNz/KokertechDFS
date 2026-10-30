# Implementation Plan: Disclose every cap the analyses apply

**Track:** disclose_every_forensics_cap_20261031
**Source finding:** F-5, F-6 and F-14 in SCAN_REPORT_Dfs_20261031.md

## Phase 1: One red test per cap

- [ ] Task: A synthetic ALEAPP table of 600 rows must report `truncated` with `record_count == 500` and `hidden_count == 100`; it fails today because `dfs/modules/forensics/aleapp_compat.py:131` reads 500 and `:116` publishes that as the count.
- [ ] Task: A two-JPEG fixture carved with `max_matches=1` must report `cap_reached is True`; it fails because `dfs/modules/forensics/carving.py:85` breaks without a flag.
- [ ] Task: One source with 25 undated records must report `undated_item_count == 25` and `undated_truncated is True`; it fails because `dfs/modules/forensics/timeline.py:340` stops the list at 20 and `:261` reports it as the count.
- [ ] Task: A capture with 250 request lines must report the total and the number omitted; it fails because `dfs/modules/network/_pcap_http.py:59,84` slices the result.
- [ ] Task: A report built from a 101-artifact case must say `showing 100 of 101 entries` and export 101 CSV rows; it fails because the templates render `[:100]` and the CSV scrapes the DOM (`dfs/templates/technical_report.html:265,250`).

## Phase 2: Probe past each ceiling

- [ ] Task: Read `limit + 1` in ALEAPP and set `record_count`, `truncated` and `hidden_count` from the probe.
- [ ] Task: Probe one match past `max_matches` in carving, return `max_matches`, `cap_reached` and `hidden_count`, and compute the byte totals over every source scanned, sidecars included.
- [ ] Task: Count the undated rows without building the full list, and derive `undated_item_count` and `undated_truncated` from the true total.
- [ ] Task: Return the HTTP totals and the omitted count from `extract_http_requests` and `extract_http_responses`.
- [ ] Task: Follow `dfs/modules/forensics/recovery.py`'s `fragment_cap_reached` probe, including its comment that equality with the cap is not evidence the scan stopped there.

## Phase 3: Render the shortfall

- [ ] Task: Print `showing N of M` for the carve and HTTP summaries in `dfs_headless_cli/forensics.py`, matching the wording the SQLite panel already uses.
- [ ] Task: Render `showing {{ evidence_inventory[:100]|length }} of {{ evidence_inventory|length }} entries` in `dfs/templates/technical_report.html:247` and `dfs/templates/executive_report.html:505`, and build the CSV from the report context instead of the rendered table.
- [ ] Task: Gate `- SQLite tables:` and `- Timeline events:` in `dfs-tui/src/app/results/forensics_context.rs:10,26` on `truncated`/`hidden_count`/`total_event_count`, as the fragment branch in the same file already does.
- [ ] Task: Update `dfs-tui/src/app/tests/result_view.rs:349` and add a capped-payload case for both lines.
- [ ] Task: Correct the archived claim that both surfaces say `showing 200 of 205` in `conductor/archive/sqlite_analysis_must_report_truncation_20261025/plan.md`, which was true of the Python callback and not of the Rust pane.

## Phase 4: Verify

- [ ] Task: Run `./.venv/Scripts/python.exe -m pytest tests/unit -k "aleapp or carving or timeline or pcap or reporting_html" -q` and record the pass count.
- [ ] Task: Run `cargo test --offline` in `dfs-tui` and record the pass count.
- [ ] Task: Run `ruff check`, `ruff format --check`, `ty check` and `cargo fmt --all --check`.
- [ ] Task: Conductor - User Manual Verification 'Every cap is disclosed' (Protocol in workflow.md)

## Risks

- The report templates are the largest source of pinned string assertions in the suite; changing the heading will break tests that match the old sentence. Update the assertions to the new sentence rather than reverting the change.
- The CSV currently reads the DOM, so moving it to the context changes what a browser user downloads; keep the column order identical so an existing exhibit list still lines up.
- ALEAPP tables are third-party data: a `LIMIT` probe on a table with a broken schema must not turn the artifact into a failure. F-1's status channel is the place for a read error, not this track.
