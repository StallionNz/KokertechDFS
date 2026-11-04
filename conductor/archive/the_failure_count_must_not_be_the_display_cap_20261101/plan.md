# Implementation Plan: The failure count must not be the display cap

**Track:** the_failure_count_must_not_be_the_display_cap_20261101
**Source finding:** ENHANCE-1 in conductor/audits/ADVISORY_Dfs_20261031.md

## Phase 1: Red test

- [x] Task: Extend `tests/unit/test_acquisition.py` with the 80-failure payload, the under-the-cap payload, and the shallowest-first ordering case. Observed failing: `KeyError`/missing `failed_total`, and `failures[0]["source"] == "deep-59"` on the ordering case.
- [x] Task: Extend `tests/unit/test_report_partial_acquisition.py` with the rendered case. Observed failing: the section's last detail was a failure line, not a count of what was omitted.

## Phase 2: Count the walk, bound the detail

- [x] Task: Add `iter_acquisition_failures`, a breadth-first generator that visits the whole payload; `collect_acquisition_failures` becomes an `islice` of it, so its `limit` bounds the slice and not the walk.
- [x] Task: `summarize_acquisition` walks once, counting `failed_total` while keeping the first `limit` entries, and states "(showing 50 of 80)" in `summary` when the two differ. `failed_count` keeps its meaning — the length of the carried slice — and the docstring says so.

## Phase 3: Say what the report left out

- [x] Task: `dfs/modules/reporting/context.py` appends "... and N more not listed" after the ten details it shows, and the preview note prints `failed_total`.

## Phase 4: Verify

- [x] Task: `pytest tests/unit/test_acquisition.py tests/unit/test_report_partial_acquisition.py tests/unit/test_reporting_html.py tests/unit/test_case_reporting_optimization.py tests/unit/test_report_certification.py tests/test_export_manifest_regression.py tests/unit/test_network_parser_status.py` exit 0.
- [x] Task: `ruff check`, `ruff format --check` and `ty check` exit 0 on the changed files.

## Risks

- `failed_count` keeps its old meaning but not its old value: a caller that
  read it as the case's failure count now gets the slice length. The only
  consumer in the tree is the report context, which was changed with it and
  prints `failed_total`; `collect_acquisition_failures` is untouched in
  behaviour for any caller that only wants a bounded list.
- Breadth-first ordering changes which failures appear first in a report. That
  is the point of the change; no test depended on the old order.
- The walk is still bounded by `_MAX_SCAN_DEPTH` and by the payload's own size,
  so a pathological payload is a walk over what the case already holds, not an
  unbounded traversal.
