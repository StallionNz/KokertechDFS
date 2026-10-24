# Implementation Plan: Budget the size of the delivered bundle

**Track:** the_delivered_bundle_needs_a_size_budget_20261025
**Source finding:** REL-10 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Measure the current bundle (`du -sb dist/kokertechdfs`) and record the number; confirm no existing check reads it.

## Phase 2: Change

- [ ] Add a bundle-size check to the footprint script and call it from the packaging job with a ceiling justified by the measurement.

## Phase 3: Verify

- [ ] The check fails when 100 MB of fixtures are added to the spec and passes on the real bundle.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- A ceiling close to today's size will fail on every dependency bump; leave room and document the headroom rather than pinning the exact number.
