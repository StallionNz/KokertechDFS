# Feature Specification: Load the case manifest once per report

## Overview

`build_report_context` loads the case manifest at `dfs/modules/reporting/context.py:68`, then loads it again through `summarize_case_manifest(case_dir)` at line 70, again through `case_evidence_inventory(case_dir)` at line 71, and again through `case_integrity_report` at line 74. Each load runs three `SELECT *` scans in `CaseStore.load_manifest` (`dfs/core/_case_store.py:776`) and rebuilds a dataclass per row. On a 2,000-artifact case that is four full reconstructions before a single line of the report renders. The cost is unmeasured — this audit took no timings.

## Goals

- One manifest load serves the whole report context.
- The rendered report is byte-identical for the same case.

## Scope

**In:** `dfs/modules/reporting/context.py` and the `_manifest`/`artifacts` parameters of `summarize_case_manifest`, `case_evidence_inventory` and `case_integrity_report`.
**Out:** the inventory computation itself and the manifest schema.

## Acceptance criteria

- [ ] The measurement named in the finding's `Verify` line is taken before and after, with both numbers recorded: one load after the change, four today.
- [ ] The same test fixtures produce identical report context and rendered HTML.
