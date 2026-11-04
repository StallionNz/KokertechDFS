# Feature Specification: The failure count must not be the display cap

## Overview

`dfs/core/acquisition.py` walks a report payload for recorded acquisition
failures and stops the walk at `_MAX_FINDINGS = 50`; `summarize_acquisition`
then publishes `failed_count: len(failures)`. A case with 80 unreadable sources
therefore renders "partial: 50 sources unreadable" — the sentence that proves a
case was partly read states the cap instead of the count. The walk is also a
LIFO stack, so which 50 survive is arbitrary and a deep branch can crowd a
top-level failure out of the list entirely.

Found as `ENHANCE-1` in `conductor/audits/ADVISORY_Dfs_20261031.md`.

## Goals

- Count every failure the payload records; keep only a bounded slice as detail.
- Name both numbers wherever a count is rendered, so no surface can present the
  cap as the total.
- Show the shallowest failures first, so the detail a reader sees is the one
  nearest the case's own top level.

## Scope

**In:** `dfs/core/acquisition.py` (`iter_acquisition_failures`,
`collect_acquisition_failures`, `summarize_acquisition`) and the one consumer,
the "Acquisition completeness" section, highlight and preview note in
`dfs/modules/reporting/context.py`.

**Out:** `AcquisitionLog`, which counts what a single acquisition path recorded
and never had a cap; the templates, which render `summary` and `details`
verbatim and need no change; every module that records failures.

## Acceptance criteria

- [x] A payload with 80 recorded failures summarizes as `failed_total == 80`,
      `failures_truncated is True`, `len(failures) == 50` and a summary that
      reads "partial: 80 sources unreadable (showing 50 of 80)".
- [x] A payload under the cap carries `failed_total == failed_count` and a
      summary with no truncation phrase.
- [x] The detail slice is breadth-first: a top-level failure precedes 60 failures
      nested one level deeper.
- [x] The rendered report section lists ten details and a final line naming how
      many were not listed; the preview note states the total.
