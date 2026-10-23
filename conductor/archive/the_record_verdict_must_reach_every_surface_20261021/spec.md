# Feature Specification: The record verdict must reach every surface

## Overview

`dfs/core/_case_reporting.py:323` computes `case_record_status` — the verdict that folds the
store's event-chain state into the artifact verdict — and everything that presents it drops it or
re-derives part of it. Five faces of one defect, all recorded in `SCAN_REPORT_Dfs_20261021.md`
§6:

- `dfs/modules/reporting/html_report.py:2528` builds the custody badge from
  `summary.custody_chain_status` only, so a case whose event log is broken still renders
  `verified`.
- `dfs/modules/reporting/context.py:1030` lists `custody_chain_status` in the comparison integrity
  rows and not `case_record_status`.
- `dfs_headless_cli/report.py:168` prints `event_chain_status` in the text report but never
  `case_record_status`.
- `dfs_headless_cli/report.py:434` — `report integrity` always exits 0, so the one CLI surface that
  answers "is this case intact?" cannot gate anything.
- `kokertechdfs/exports.py:195` defaults a missing verification block to `{"status": "verified"}`,
  and `dfs/core/_case_reporting.py:274` returns `custody_status = "verified"` for an inventory with
  no artifacts in it.
- `kokertechdfs/auth_log.py:203` computes `AuthLogRead.status` and `broken_at`, and no module in
  `kokertechdfs/` reads either.

`git grep -n case_record_status` returns the producer, two tests and `CHANGELOG.md`: the key is
tested and never rendered. A reader of the HTML report — the artifact an examiner hands over —
cannot tell that the case's own record was tampered with.

## Goals

- Every surface that reports a case's integrity reports the record verdict as well, under its own
  name, without merging it into the evidence verdict.
- `report integrity` returns an exit status a script can gate on.
- No surface asserts `verified` over evidence or a verification that does not exist.

## Scope

**In:** the empty-inventory branch in `_case_reporting`; a `--check` flag with exit codes on
`report integrity`; the export adapter default; the HTML custody badge; the comparison rows; the
CLI text renderer; the GUI's auth-trail status and broken index.

**Out:** folding `case_record_status` back into `custody_chain_status`. The archived
evidence-integrity track separated them deliberately — a lost event row is a statement about the
record, not about the artifact bytes — and `dfs/core/_case_reporting.py:283` explains why. The fix
is to show both, not to merge them. Also out: any new command. `report integrity` already exists;
it needs an exit code, not a sibling.

## Acceptance Criteria

- [ ] A case whose store has one deleted event row renders an HTML page that shows the record
      verdict `invalid`, beside a custody badge that reports the evidence state; neither word
      stands in for the other.
- [ ] The comparison integrity table contains a `case_record_status` row, and a before/after pair
      that differs only in the event chain shows `changed`.
- [ ] `report integrity` text output names the record verdict, not just `event_chain_status`.
- [ ] `report integrity --check` exits `0` for `verified`, `1` for `unverified`, `2` for `invalid`,
      and prints the advisory to stderr; without `--check` the command behaves as it does today.
- [ ] `_chain_report_context` given a result with no `chain_summary` yields
      `{"status": "unknown"}`, never `verified`.
- [ ] A case with `artifact_count: 0` does not report `custody_chain_status: verified`; it reports a
      distinct state and an advisory that says there is nothing to verify.
- [ ] With a case active, the GUI shows the auth-trail status and, when it is `failed`, the index of
      the record that failed, in an accessible status line.

## Verification

```bash
pytest tests/unit/test_case_event_chain.py tests/unit/test_reporting_html.py \
       tests/unit/test_case_reporting_optimization.py tests/gui/test_auth_log.py
dfs report integrity --case-dir <fixture> --check; echo $?   # 0 on an intact case, 2 on a tampered one
```

A single case fixture is reused by the HTML, comparison and text checks so the three surfaces are
proven against the same broken record rather than three different ones.
