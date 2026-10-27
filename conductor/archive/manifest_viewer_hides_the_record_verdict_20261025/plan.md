# Implementation Plan: Show the case-record verdict in the manifest viewer's integrity tab

**Track:** manifest_viewer_hides_the_record_verdict_20261025
**Source finding:** UI-8 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write the failing GUI test named in the finding's `Verify` line and confirm it fails for the stated reason.

## Phase 2: Change

- [x] Add "Custody chain" and "Case record" rows from `integrity.summary` with the reports' verdict vocabulary, and relabel the entry-hash value.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; GUI tests need `QT_QPA_PLATFORM=offscreen`.

## Risks

- The viewer is also opened for cases with no integrity report; the new rows must read `unknown` there rather than failing the dialog.

## Phase log (2026-10-26)

Landed in `974d02a` and never ticked. The badge above the integrity counts now
reads `Chain of custody: <verdict>    Case record: <verdict>` from
`integrity.summary["custody_chain_status"]` and `["case_record_status"]`
(`kokertechdfs/ui/manifest_viewer.py:623-641`), falling back to the older
`custody_chain.verification.status` shape and then to `unknown`, so a case with
no report still renders. The entry-hash rows keep their own vocabulary
(`Verified`, `Modified`, `Missing`, `Unreadable`) rather than borrowing the
custody word.

Pinned by `tests/gui/test_manifest_viewer_integrity.py`:
`test_the_integrity_tab_names_the_case_record_verdict` renders custody
`verified` beside `case_record_status: invalid` and reads `Case record: invalid`
back out of the tab.
