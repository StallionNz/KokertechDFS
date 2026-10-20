# Implementation Plan: Truncation and failure must not read as empty

Track type: bugfix. Findings: F-5, F-6 (report §4, §8.4 rank 4).

Each phase leaves the suite green and the product shippable. The test for a
behaviour is written first and must fail for the stated reason before the
implementation lands.

## Phase 1: A bounded scan is an outcome, not silence

F-5. The scanner already holds an `AcquisitionLog`; the defect is that the cap
never writes to it.

- [ ] Task: Write the failing test in `tests/unit/test_apk_secrets_truncation.py`:
  build a zip with 500 innocuous `.txt` entries and a 501st containing an AWS key,
  then assert `scan_archive_with_status(apk).status.value != "empty"`. Run it
  first and record `empty 0 0` (report §10.2) as the observed failure.
- [ ] Task: Add the control test in the same file: the same 500 entries with no
  secret must still report `empty` with no acquisition errors.
- [ ] Task: Add the in-cap test: a secret among the first 500 entries is still
  found, with the same status as today.
- [ ] Task: Record the truncation through `acquisitions.record(...)` at the cap
  boundary in `dfs/modules/apk/secrets.py:214`, naming the cap and the entry at
  which scanning stopped.
- [ ] Task: Make the status derivation (`dfs/modules/apk/secrets.py:242`) treat a
  recorded truncation as an incomplete scan rather than `empty`.
- [ ] Task: Verify with
  `./.venv/Scripts/python.exe -m pytest tests/unit/test_apk_secrets_truncation.py -q`
  and with the report §10.2 script, which must no longer print `empty`.
- [ ] Task: Conductor - User Manual Verification 'Phase 1: A bounded scan is an outcome, not silence' (Protocol in workflow.md)

## Phase 2: A capture that fails to parse says so

F-6, then the track's documentation.

- [ ] Task: Write the failing test in `tests/unit/test_network_parser_status.py`:
  assert `analyze_pcap(path)` for a file containing `b"not a capture"` returns a
  status key marking failure. Run it first and record the current key list —
  no status key (report §10.3).
- [ ] Task: Add the control test: a well-formed capture still yields its packet
  counts and an `ok` outcome, and an empty-but-valid capture yields `empty`.
- [ ] Task: Return the outcome from `dfs/modules/network/parser.py:160`, carrying
  the parse error from the native path (`:49`) and the scapy fallback (`:103`)
  into the result instead of leaving them in the log only.
- [ ] Task: Confirm every existing consumer still reads the payload it expects:
  `pytest tests/unit -q -k "network or pcap"`.
- [ ] Task: Record the behaviour change under `## [Unreleased]` in `CHANGELOG.md`.
- [ ] Task: Run the full gate and record the result:
  `./.venv/Scripts/python.exe -m pytest -q`.
- [ ] Task: Conductor - User Manual Verification 'Phase 2: A capture that fails to parse says so' (Protocol in workflow.md)
