# Implementation Plan: Evidence integrity the report can defend

Track type: bugfix. Findings: F-1, F-2, F-3 (report §4, §8.4 rank 3).

Each phase leaves the suite green and the product shippable. The test for a
behaviour is written first and must fail for the stated reason before the
implementation lands.

## Phase 1: One hash, one truth — DONE

Consolidate F-3 first: the verdict fix in Phase 2 needs one answer to "what is
this file's hash", and the four current answers disagree.

- [x] Task: Write `tests/unit/test_sha256_helper.py` asserting one helper returns
  `(digest, size)` for a known file and raises on an unreadable path, and that
  `grep -rn "def _sha256_file" dfs/` has a single hit. Run it and confirm it
  fails on the duplicate-definition assertion.
- [x] Task: Add the shared helper in `dfs/core` and point
  `dfs/core/custody.py:47`, `dfs/core/_case_common.py:24`,
  `dfs/modules/reporting/chain_of_custody.py:79` and
  `dfs/modules/runtime/booster.py:274` at it; no call site keeps a private copy.
- [x] Task: Remove the `"unreadable"` digest contract (`dfs/core/custody.py:55`):
  an unreadable file must raise or return an explicit failure value, never a
  string that compares equal to every other unreadable file.
- [x] Task: Re-run `pytest tests/unit -q` and confirm zero regressions; verify with
  `./.venv/Scripts/python.exe -m pytest tests/unit/test_sha256_helper.py -q` and
  `grep -rn "def _sha256_file" dfs/` (one path).
- [x] Task: Conductor - User Manual Verification 'Phase 1: One hash, one truth' (Protocol in workflow.md)

## Phase 2: The verdict follows the inventory — DONE

The one thing this track exists for (report §8.6).

- [x] Task: Write the failing test in `tests/unit/test_case_integrity_custody.py`:
  create a workspace, register one artifact, overwrite its bytes, and assert
  `summary["modified_count"] == 1` **and** `summary["custody_chain_status"] != "verified"`.
  Run it first and record the observed failure — on today's code it prints
  `1 verified` (report §10.1).
- [x] Task: Add the untouched-case test beside it: same workspace without the
  rewrite prints `0 verified`.
- [x] Task: Add the missing-artifact test: delete the registered file and assert
  the status is `unverified`, not `invalid` and not `verified`.
- [x] Task: Implement the derivation in `dfs/core/_case_reporting.py:259`:
  `modified`/`unreadable` ⇒ `invalid`, `missing` ⇒ `unverified`, else `verified`.
- [x] Task: Keep the chain's own verdict under a separate key in the returned
  `custody_chain` block, and assert in the tests that it is still present and
  distinct from the summary status.
- [x] Task: Make the advisory text agree with the derived status
  (`dfs/core/_case_reporting.py` advisory branch) — an `invalid` status must not
  sit beside "completed without detected artifact drift".
- [x] Task: Verify through the report surface as well as the unit test: the same
  script from report §10.1 prints `1 invalid`, and the HTML report's chain badge
  no longer reads verified for that case.
- [x] Task: Conductor - User Manual Verification 'Phase 2: The verdict follows the inventory' (Protocol in workflow.md)

## Phase 3: The fingerprint covers the conclusions — DONE

F-2, then the track's documentation.

- [x] Task: Write the failing test: build a report context twice, differing only
  in `sections`, and assert the two `report_content_hash` values differ — or, if
  the decision is to narrow the claim, assert the stamp's docstring and the
  report label no longer mention conclusions. Run it first and confirm it fails.
- [x] Task: Extend the hashed payload in `dfs/modules/reporting/html_report.py:1920`
  to the rendered analysis payload, or narrow the docstring and label to the
  artifact/inventory data it covers. Record which option was taken and why in the
  test docstring.
- [x] Task: Confirm the report still renders: `pytest tests/unit/test_reporting_html.py -q`.
- [x] Task: Record both behaviour changes under `## [Unreleased]` in
  `CHANGELOG.md`.
- [x] Task: Run the full gate and record the result:
  `./.venv/Scripts/python.exe -m pytest -q`.
- [x] Task: Conductor - User Manual Verification 'Phase 3: The fingerprint covers the conclusions' (Protocol in workflow.md)

## Verification record (2026-10-20)

| Criterion | Command / script | Result |
|---|---|---|
| R1, tampered case | report §10.1 script | `1 invalid` (was `1 verified`) |
| R1, untouched case | same, no rewrite | `0 verified` |
| R1, missing artifact | delete the registered file | `missing_count=1`, status `unverified` |
| R2, chain verdict kept | `summary["custody_entry_chain_status"]` | `verified` for the tampered case — the log is internally consistent while the evidence is not |
| R3, advisory agrees | rendered executive report for the tampered case | badge reads `Chain of custody: invalid` (no `verified` badge cell), and "without detected artifact drift" appears nowhere in the document |
| R4, one helper | `grep -rn "def sha256_file" dfs/` | one path: `dfs/core/hashing.py:25`; `grep -rn "def _sha256_file" dfs/` returns **0** (see deviation 1) |
| R4, failure contract | `pytest tests/unit/test_sha256_helper.py -q` | 5 passed, including "an unreadable file raises" and "the custody log refuses to record a placeholder digest" |
| R5, conclusions hashed | two rendered executive reports differing only in `report_sections` | `a3c32767…` vs `dd387aed…`; re-rendering the first reproduces its hash |
| R6, pinned | `pytest tests/unit/test_case_integrity_custody.py tests/unit/test_sha256_helper.py -q` | 10 passed |
| Cost bound (one read per artifact) | 128 MiB artifact, one integrity report, best of two | **0.382 s** vs **0.777 s** with the second inventory pass — 51 % of the cost was a duplicate read, now one `sha256_file` call per artifact, pinned by `test_the_integrity_report_hashes_each_artifact_once` |
| Whole gate | `pytest -q` (entire tree, integration included) | exit **0** |
| Lint, types, footprint, reference | `ruff check`, `ruff format --check`, `ty check`, `check_footprint.py --check`, `gen_modules_reference.py --check` | exit **0** each; 8.7 MiB / 842 files; reference up to date (15 modules / 119 actions) |

### Deviation 1 — the helper's name lost its underscore

The plan's F-3 check greps for `def _sha256_file`. The single definition is now
`sha256_file` in the new `dfs/core/hashing.py`: a leading underscore means "local
to this module", and this one is imported by four of them. The check is now
`grep -rn "def sha256_file" dfs/` (one path) plus `grep -rn "def _sha256_file"
dfs/` returning nothing, which is the stronger statement — the old name exists
nowhere at all. `tests/unit/test_sha256_helper.py` walks `dfs/` for both spellings
and asserts the file list is exactly `["dfs/core/hashing.py"]`.

### Deviation 2 — the custody log now raises on an unreadable file

`log_pull`/`log_push` used to record the digest `"unreadable"` and an entry of
size 0 for a file they could not read. They now let the `OSError` out, and
`seal_artifact` no longer needs its post-hoc `sha256 == "unreadable"` guard.
`verify_artifact_seal` converts the same failure into `CustodyTamperError`, which
is what it already did by comparing the placeholder against the recorded digest.
No caller in the tree relied on the placeholder: the one test that touched the
path (`tests/unit/test_custody_sealing.py`) asserts the raise.

### Deviation 3 — the digest hashes content, not render decoration

Extending the payload meant the stamp now runs *after* rows are anchored, so the
digest would have covered `detail_anchor`, `child_artifact_ids`,
`verification_class`, `sha256_short`, `sha256_title` and recommendation anchors —
all derived at render time. `_digest_rows()` strips them before hashing. The
fingerprint therefore changes when the evidence or the conclusions change, and
not when the presentation does; `tests/unit/test_reporting_html.py`'s existing
footer test pins the exact payload, and its expectation was updated to the new
one (it now lists the added keys instead of the removed `integrity_summary`).

### Deviation 4 — the track's cost bound exposed a duplicate read

Measuring the bound ("the verdict must not require a second pass over the
evidence") found that the report as a whole took two: `case_integrity_report`
built the inventory for the verdict, then `case_chain_of_custody_items`
recomputed the same inventory for the chain payload. Three artifacts cost six
hashes; a 128 MiB artifact cost two full reads (measured: 0.777 s, of which
0.396 s was the duplicate). `case_chain_of_custody_items` now accepts the
inventory the caller already has (`_inventory=`), and `case_integrity_report`
passes it. Nothing about the verdict changed — the test pins call count, not
wall clock, so it cannot go flaky.

### Out of scope, unchanged

`load_case_manifest` still has no SQL projection, the bundle is not signed, and
the authentication log is untouched (that is the case-bundle hardening track).
