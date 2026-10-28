# Feature Specification: Do not promote a child whose parent fell outside the chain cap to a root

## Overview

`dfs/modules/reporting/html_report.py:2443-2456` truncates the node list to
`_CHAIN_MAX_NODES`, then keeps only the edges whose parent survived;
`dfs/modules/reporting/html_report.py:2486` sets `is_root` from that filtered
parent list. An artifact whose parent is outside the first 60 nodes is therefore
drawn as a root, so the rendered chain presents a dependency-free origin for
something the manifest says was derived from another artifact.

## Goals

- A node whose parent was hidden is drawn as having a hidden parent, not as an
  origin.
- The chain's caption and its shape agree about what was left out.

## Scope

**In:** the node cap, the edge filter and the `is_root` computation, plus the
rendered marker for a hidden parent.
**Out:** how the graph is laid out or drawn.

## Acceptance criteria

- [ ] `pytest tests/unit/test_reporting_html.py -k 'chain_cap_hidden_parent'`
      passes: a 70-node inventory with a late parent keeps `is_root` False.
- [ ] An uncapped chain renders exactly as it does today.
- [ ] The wrong outcome is no longer produced: a truncated chain never draws a
      connected artifact as a root.
