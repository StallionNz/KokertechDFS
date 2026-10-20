# Implementation Plan: Evidence integrity the report can defend

Track type: bugfix. Findings: F-1, F-2, F-3 (report §4, §8.4 rank 3).

Each phase leaves the suite green and the product shippable. The test for a
behaviour is written first and must fail for the stated reason before the
implementation lands.

## Phase 1: One hash, one truth

Consolidate F-3 first: the verdict fix in Phase 2 needs one answer to "what is
this file's hash", and the four current answers disagree.

- [ ] Task: Write `tests/unit/test_sha256_helper.py` asserting one helper returns
  `(digest, size)` for a known file and raises on an unreadable path, and that
  `grep -rn "def _sha256_file" dfs/` has a single hit. Run it and confirm it
  fails on the duplicate-definition assertion.
- [ ] Task: Add the shared helper in `dfs/core` and point
  `dfs/core/custody.py:47`, `dfs/core/_case_common.py:24`,
  `dfs/modules/reporting/chain_of_custody.py:79` and
  `dfs/modules/runtime/booster.py:274` at it; no call site keeps a private copy.
- [ ] Task: Remove the `"unreadable"` digest contract (`dfs/core/custody.py:55`):
  an unreadable file must raise or return an explicit failure value, never a
  string that compares equal to every other unreadable file.
- [ ] Task: Re-run `pytest tests/unit -q` and confirm zero regressions; verify with
  `./.venv/Scripts/python.exe -m pytest tests/unit/test_sha256_helper.py -q` and
  `grep -rn "def _sha256_file" dfs/` (one path).
- [ ] Task: Conductor - User Manual Verification 'Phase 1: One hash, one truth' (Protocol in workflow.md)

## Phase 2: The verdict follows the inventory

The one thing this track exists for (report §8.6).

- [ ] Task: Write the failing test in `tests/unit/test_case_integrity_custody.py`:
  create a workspace, register one artifact, overwrite its bytes, and assert
  `summary["modified_count"] == 1` **and** `summary["custody_chain_status"] != "verified"`.
  Run it first and record the observed failure — on today's code it prints
  `1 verified` (report §10.1).
- [ ] Task: Add the untouched-case test beside it: same workspace without the
  rewrite prints `0 verified`.
- [ ] Task: Add the missing-artifact test: delete the registered file and assert
  the status is `unverified`, not `invalid` and not `verified`.
- [ ] Task: Implement the derivation in `dfs/core/_case_reporting.py:259`:
  `modified`/`unreadable` ⇒ `invalid`, `missing` ⇒ `unverified`, else `verified`.
- [ ] Task: Keep the chain's own verdict under a separate key in the returned
  `custody_chain` block, and assert in the tests that it is still present and
  distinct from the summary status.
- [ ] Task: Make the advisory text agree with the derived status
  (`dfs/core/_case_reporting.py` advisory branch) — an `invalid` status must not
  sit beside "completed without detected artifact drift".
- [ ] Task: Verify through the report surface as well as the unit test: the same
  script from report §10.1 prints `1 invalid`, and the HTML report's chain badge
  no longer reads verified for that case.
- [ ] Task: Conductor - User Manual Verification 'Phase 2: The verdict follows the inventory' (Protocol in workflow.md)

## Phase 3: The fingerprint covers the conclusions

F-2, then the track's documentation.

- [ ] Task: Write the failing test: build a report context twice, differing only
  in `sections`, and assert the two `report_content_hash` values differ — or, if
  the decision is to narrow the claim, assert the stamp's docstring and the
  report label no longer mention conclusions. Run it first and confirm it fails.
- [ ] Task: Extend the hashed payload in `dfs/modules/reporting/html_report.py:1920`
  to the rendered analysis payload, or narrow the docstring and label to the
  artifact/inventory data it covers. Record which option was taken and why in the
  test docstring.
- [ ] Task: Confirm the report still renders: `pytest tests/unit/test_reporting_html.py -q`.
- [ ] Task: Record both behaviour changes under `## [Unreleased]` in `CHANGELOG.md`.
- [ ] Task: Run the full gate and record the result:
  `./.venv/Scripts/python.exe -m pytest -q`.
- [ ] Task: Conductor - User Manual Verification 'Phase 3: The fingerprint covers the conclusions' (Protocol in workflow.md)
