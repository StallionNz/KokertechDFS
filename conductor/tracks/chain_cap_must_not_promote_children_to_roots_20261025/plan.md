# Implementation Plan: Do not promote a child whose parent fell outside the chain cap to a root

**Track:** chain_cap_must_not_promote_children_to_roots_20261025
**Source finding:** REPO-9 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Add the failing test from the `Verify` line: a 70-node inventory with a
      late parent currently yields `is_root == True` for the surviving child.

## Phase 2: Fix

- [ ] Record a hidden parent on the node instead of dropping the dependency,
      and render that state (for example an inbound stub edge) rather than a root.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`,
      `ruff format --check` and `ty check`.

## Risks

- The SVG layout places roots explicitly; a node that is neither root nor fully
  connected must still be positioned, so check the rendered tree for the cap
  case as well as the test.
