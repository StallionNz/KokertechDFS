# Implementation Plan: Make the result filter filter what the view actually shows

**Track:** result_filter_does_not_filter_the_tree_20261025
**Source finding:** UI-5 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing GUI test named in the finding's `Verify` line and confirm it fails for the stated reason.

## Phase 2: Change

- [ ] Filter the tree model too (hide items whose row text does not match, keeping matched parents visible), or state that the filter covers the table and switch views when the user types.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; GUI tests need `QT_QPA_PLATFORM=offscreen`.

## Risks

- Hiding a tree row whose descendant matches removes the match from view; the filter must keep ancestors visible.
