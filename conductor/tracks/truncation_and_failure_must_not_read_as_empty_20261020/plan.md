# Implementation Plan: Truncation and failure must not read as empty

Track type: bugfix. Findings: F-5, F-6 (report §4, §8.4 rank 4).

Each phase leaves the suite green and the product shippable. The test for a
behaviour is written first and must fail for the stated reason before the
implementation lands.

## Phase 1: A bounded scan is an outcome, not silence — DONE

F-5. The scanner already holds an `AcquisitionLog`; the defect is that the cap
never writes to it.

- [x] Task: Write the failing test in `tests/unit/test_apk_secrets_truncation.py`:
  build a zip with 500 innocuous `.txt` entries and a 501st containing an AWS key,
  then assert `scan_archive_with_status(apk).status.value != "empty"`. Run it
  first and record `empty 0 0` (report §10.2) as the observed failure.
- [x] Task: Add the control test in the same file: the same 500 entries with no
  secret must still report `empty` with no acquisition errors.
- [x] Task: Add the in-cap test: a secret among the first 500 entries is still
  found, with the same status as today.
- [x] Task: Record the truncation through `acquisitions.record(...)` at the cap
  boundary in `dfs/modules/apk/secrets.py:214`, naming the cap and the entry at
  which scanning stopped.
- [x] Task: Make the status derivation (`dfs/modules/apk/secrets.py:242`) treat a
  recorded truncation as an incomplete scan rather than `empty`.
- [x] Task: Verify with
  `./.venv/Scripts/python.exe -m pytest tests/unit/test_apk_secrets_truncation.py -q`
  and with the report §10.2 script, which must no longer print `empty`.
- [x] Task: Conductor - User Manual Verification 'Phase 1: A bounded scan is an outcome, not silence' (Protocol in workflow.md)

## Phase 2: A capture that fails to parse says so — DONE

F-6, then the track's documentation.

- [x] Task: Write the failing test in `tests/unit/test_network_parser_status.py`:
  assert `analyze_pcap(path)` for a file containing `b"not a capture"` returns a
  status key marking failure. Run it first and record the current key list —
  no status key (report §10.3).
- [x] Task: Add the control test: a well-formed capture still yields its packet
  counts and an `ok` outcome, and an empty-but-valid capture yields `empty`.
- [x] Task: Return the outcome from `dfs/modules/network/parser.py:160`, carrying
  the parse error from the native path (`:49`) and the scapy fallback (`:103`)
  into the result instead of leaving them in the log only.
- [x] Task: Confirm every existing consumer still reads the payload it expects:
  `pytest tests/unit -q -k "network or pcap"`.
- [x] Task: Record the behaviour change under `## [Unreleased]` in `CHANGELOG.md`.
- [x] Task: Run the full gate and record the result:
  `./.venv/Scripts/python.exe -m pytest -q`.
- [x] Task: Conductor - User Manual Verification 'Phase 2: A capture that fails to parse says so' (Protocol in workflow.md)

## Verification record (2026-10-20)

| Criterion | Command / script | Result |
|---|---|---|
| R1/R3, secret past the cap | report §10.2 script (500 entries + `assets/zzz_last.txt`) | `failed 0 1` (was `empty 0 0`); the recorded error names the cap — `SecretScanTruncated: entry cap of 500 reached before assets/zzz_last.txt` |
| R3, control archive | same archive without the secret | `empty`, no matches, no errors — the fix does not turn every scan into a warning |
| R3, secret inside the cap | secret at entry 3 | `ok`, one `aws` match, no errors |
| R2, cap still a cap | `max_files=2` over five entries | no matches; the walk stops and says so (`failed`) |
| R4, unparseable capture | `analyze_pcap(b"not a capture")` | `status="failed"`, `error="native parser: ValueError: Invalid PCAP/PCAPNG file format; scapy fallback: Scapy_Exception: Not a supported capture file"`, and every pre-existing payload key still present |
| R4, well-formed capture | scapy-written 4-packet pcap | `status="ok"`, `error=None`, `total_packets >= 4` |
| R4, valid but empty | header-only pcap | `status="empty"`, `error=None` — distinguishable from the failure above |
| R4 reaches storage | `summarize_pcap` / `extract_api_endpoints_from_pcap` on a broken file | both carry `status="failed"`; the summary also carries an `acquisition_errors` entry |
| Product property, payload | `build_report_context(artifacts=…)` for either result | acquisition `partial` with the source named, and the "Acquisition is incomplete" highlight — for both the truncated APK scan and the failed capture |
| Product property, stored artifact | case with a registered `network-analysis` artifact built by `summarize_pcap`, executive report rendered | acquisition `partial: 1 source unreadable`, the section's detail names `bad.pcap`, and the rendered report carries the "Acquisition is incomplete" highlight (see deviation 4 — this did **not** work on the first attempt) |
| Whole gate | `pytest -q` (entire tree) | exit **0** |
| Lint, types | `ruff check`, `ruff format --check`, `ty check` | exit **0** each (617 files) |

### Deviation 1 — the truncated status is `failed`, not `partial`

`AcquisitionStatus` defines `ok`/`empty`/`failed`, and the track's out-of-scope
section forbids new values. A walk that stopped early is reported as `failed`
with a recorded reason, which is the closest existing value and satisfies R3
("not `empty`").

### Deviation 2 — the truncation is recorded as an exception

`AcquisitionLog.record` takes a `BaseException`, so the boundary records
`SecretScanTruncated`, a module-local exception whose message names the cap and
the first unscanned entry. The exception is never raised to the caller: the scan
returns its result as before, with the status and the error list carrying the
outcome.

### Deviation 3 — the outcome had to travel through two more layers

`analyze_pcap` alone would not have reached the report: `summarize_pcap` and
`extract_api_endpoints_from_pcap` build fresh payloads and dropped the outcome,
and `_traffic_analysis_payload` (the report's view of a stored analysis) dropped
it again. All three now carry `status`/`error`, and the report's view converts a
failed status into an `acquisition_errors` entry so the acquisition-completeness
section names the capture instead of rendering a clean, empty analysis. Verified
at the report context, not just at the parser.

While threading the analysis through, `summarize_pcap` stopped parsing the same
file twice (`extract_api_endpoints_from_pcap` now accepts the analysis the
caller already has), so the stored summary and the discovery cannot disagree and
the capture is read once instead of twice.

### Deviation 4 — the report-level check caught a gap the unit tests missed

The first version of the report test passed `summarize_pcap`'s output straight
into `build_report_context(artifacts=…)`, which the acquisition scan walks. The
real path is different: the summary is stored as a registered
`network-analysis` artifact and rendered through `_traffic_analysis_payload`,
and `summarize_acquisition` was only given `{artifacts, evidence}` — so the
context rendered `status: failed` in the traffic section while the acquisition
summary still said `complete`, with no highlight and no detail line. Caught by
building a real case and rendering the executive report, not by the unit tests.
The acquisition payload now also carries `traffic_analyses` and `apk_analyses`,
and `test_a_registered_analysis_of_a_failed_capture_marks_the_report_partial`
pins the registered-artifact path (acquisition `partial`, section `high`, detail
naming the capture).

### Out of scope, unchanged

The 256 MB / 250,000-packet ceilings in `dfs-core/src/pcap.rs`, streaming the
capture instead of reading it whole, the exploit modules' success reporting
(F-7–F-9), and any new acquisition status value.
