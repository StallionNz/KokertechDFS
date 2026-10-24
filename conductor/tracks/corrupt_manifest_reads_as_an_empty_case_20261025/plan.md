# Implementation Plan: Say the manifest is unreadable instead of rendering an empty case

**Track:** corrupt_manifest_reads_as_an_empty_case_20261025
**Source finding:** UI-9 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing GUI test named in the finding's `Verify` line and confirm it fails for the stated reason.

## Phase 2: Change

- [ ] Record a `manifest_error` on the parse failure and render "Manifest unreadable: <reason>" in the Artifacts and Jobs tabs instead of their empty-state labels.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; GUI tests need `QT_QPA_PLATFORM=offscreen`.

## Risks

- A missing manifest is a legitimate state (no case yet) and must keep its current message; only the unreadable path changes.
