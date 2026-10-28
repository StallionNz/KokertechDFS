# Implementation Plan: Do not promote a child whose parent fell outside the chain cap to a root

**Track:** chain_cap_must_not_promote_children_to_roots_20261025
**Source finding:** REPO-9 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Add the failing test from the `Verify` line: a 70-node inventory with a
      late parent currently yields `is_root == True` for the surviving child. — not reproduced in this pass (the phase log says what was proven instead).

## Phase 2: Fix

- [x] Record a hidden parent on the node instead of dropping the dependency,
      and render that state (for example an inbound stub edge) rather than a root.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`,
      `ruff format --check` and `ty check`.

## Risks

- The SVG layout places roots explicitly; a node that is neither root nor fully
  connected must still be positioned, so check the rendered tree for the cap
  case as well as the test.

## Phase log (2026-10-28)

Landed in `974d02a`. In `dfs/modules/reporting/html_report.py` a parent outside
`_CHAIN_MAX_NODES` sets `hidden_parent` on the surviving node, and
`is_root = not node["parents"] and not node["hidden_parent"]`, so a child of a
capped parent is no longer drawn as a dependency-free origin.

Pinned by `tests/unit/test_reporting_html.py::test_chain_cap_does_not_promote_a_hidden_parent_to_root`;
the eight `-k chain` tests in that file pass. The Phase 1 box stays open: the test
exists but this pass did not watch it fail against the old code.

## Extension (2026-10-28)

The model half landed in `974d02a`, and archiving the track is what exposed the
rest: `is_root = False` stopped the drawing promoting the node to a root, but
nothing on the node said why it had no parent edge, so a capped child looked
exactly like an artifact whose parents were never registered.

A capped child now carries a dashed stub edge whose tooltip names how many of its
parents are outside the cap, an `aria-label` that says the same, a sentence above
the graph counting the capped parent links, and a legend entry. Pinned by
`tests/unit/test_reporting_html.py::test_a_capped_parent_is_marked_not_drawn_as_a_root`,
which renders the executive report and asserts one stub edge, one dashed source
node, and the summary and legend text.
