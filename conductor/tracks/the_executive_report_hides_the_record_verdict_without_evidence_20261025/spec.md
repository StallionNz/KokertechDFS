# Feature Specification: Show the case-record verdict in the executive report when there is no evidence chain

## Overview

The executive template's only record badge sits inside `{% if evidence_chain and not evidence_chain.get('empty') %}` at `dfs/templates/executive_report.html:819`, with the badge itself at line 832. The integrity seal above the inventory reads `integrity.summary.custody_chain_status` only, while `dfs/templates/technical_report.html:232-237` renders both verdicts from `integrity.summary` with no dependence on inventory size. The archived goal of the record-verdict track is that "every surface that reports a case's integrity reports the record verdict as well, under its own name". For a case with no registered artifacts whose store event chain was edited, the executive page contains no `Case record:` text anywhere, so an examiner cannot see that its audit trail no longer verifies — and the two templates disagree about the same case.

## Goals

- The executive report shows the case-record verdict for every case, including one whose evidence chain is empty.
- The verdict is taken from `integrity.summary`, as the technical template already does, so the two surfaces cannot drift.

## Scope

**In:** the integrity seal block in `dfs/templates/executive_report.html`, and a test in `tests/unit/test_record_verdict_surfaces.py`.
**Out:** the technical template, the chain card's own badges for populated cases, and the verdict computation.

## Acceptance criteria

- [ ] A new test renders `executive_report.html` with `integrity=case_integrity_report(<empty case with a deleted event>)` and asserts `Case record: invalid` is in the page; it fails against the current template.
- [ ] The existing executive-report tests and `tests/unit/test_record_verdict_surfaces.py` still pass.
