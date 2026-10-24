# Implementation Plan: Show the case-record verdict in the manifest viewer's integrity tab

**Track:** manifest_viewer_hides_the_record_verdict_20261025
**Source finding:** UI-8 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing GUI test named in the finding's `Verify` line and confirm it fails for the stated reason.

## Phase 2: Change

- [ ] Add "Custody chain" and "Case record" rows from `integrity.summary` with the reports' verdict vocabulary, and relabel the entry-hash value.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; GUI tests need `QT_QPA_PLATFORM=offscreen`.

## Risks

- The viewer is also opened for cases with no integrity report; the new rows must read `unknown` there rather than failing the dialog.
