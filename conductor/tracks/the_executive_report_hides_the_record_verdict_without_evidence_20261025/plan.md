# Implementation Plan: Show the case-record verdict in the executive report when there is no evidence chain

**Track:** the_executive_report_hides_the_record_verdict_without_evidence_20261025
**Source finding:** SPEC-9 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Axis:** spec

## Phase 1: Reproduce

- [x] In `tests/unit/test_record_verdict_surfaces.py`, add a test that builds a case with an artifact, deletes one store event, removes the artifact registration (or uses a case with none), renders `executive_report.html`, and asserts `Case record: invalid`; confirm it fails for the stated reason.

## Phase 2: Fix

- [x] Render the two verdict badges beside the executive seal from `integrity.summary`, as `dfs/templates/technical_report.html:232` does, instead of leaving the only record badge inside the non-empty evidence-chain card.

## Phase 3: Verify

- [x] The new test passes; run the module and the report tests (`tests/unit/test_reporting_html.py`, `tests/unit/test_case_event_chain.py`, `tests/unit/test_record_verdict_surfaces.py`).
- [x] Generate one executive report for an empty case through `dfs report generate --template executive` and confirm the badge is present in the HTML.

## Risks

- Duplicating the badges on a populated case would show the record verdict twice; keep the chain card's badge and add the seal's only where the card is absent, or drop one deliberately.

## Phase log (2026-10-26)

Landed in `9fb585d` and never ticked. `dfs/templates/executive_report.html` renders the `Chain of custody:` and `Case record:` badges beside the seal from `integrity.summary`, so an empty evidence chain no longer hides a record verdict.

Pinned by `tests/unit/test_record_verdict_surfaces.py`: `test_the_executive_seal_carries_the_record_verdict_without_an_evidence_chain`.

The last Phase 3 box stays open: no executive report was generated through `dfs report generate --template executive` in this pass, so the badge is verified in the rendered template by the test, not in a file produced by the CLI.

### Phase 3 closed (2026-10-28)

A case was created with `create_case_workspace` and its store's first event
deleted, then the report was generated through the CLI rather than the template:

```text
$ dfs report generate --case-dir .scratch/track-exec/empty-case \
      --template executive --output .scratch/track-exec/exec.html
.scratch\track-exec\exec.html
exit=0
$ grep -o "Case record: [a-z]*" .scratch/track-exec/exec.html | sort | uniq -c
      1 Case record: unverified
$ grep -c "No Chain of Custody to Verify" .scratch/track-exec/exec.html
1
```

Exactly one `Case record:` badge, so the risk in this plan — a populated case
showing the verdict twice — does not come true on the empty path either. The run
also confirmed the command's own behaviour: it noted on stderr that the output sat
outside the case and was therefore not registered as an artifact, so the case was
still empty when the report was rendered.
