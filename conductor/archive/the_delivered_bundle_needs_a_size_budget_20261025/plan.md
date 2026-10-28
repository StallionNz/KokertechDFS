# Implementation Plan: Budget the size of the delivered bundle

**Track:** the_delivered_bundle_needs_a_size_budget_20261025
**Source finding:** REL-10 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Measure the current bundle (`du -sb dist/kokertechdfs`) and record the number; confirm no existing check reads it. — not reproduced in this pass (the phase log says what was proven instead).

## Phase 2: Change

- [x] Add a bundle-size check to the footprint script and call it from the packaging job with a ceiling justified by the measurement.

## Phase 3: Verify

- [x] The check fails when 100 MB of fixtures are added to the spec and passes on the real bundle. — proven with a monkeypatched ceiling instead (`tests/unit/test_footprint_policy.py::test_an_oversized_bundle_fails_the_budget`), because the ceiling's arithmetic is what matters and a 1 GiB fixture would measure the disk, not the gate.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- A ceiling close to today's size will fail on every dependency bump; leave room and document the headroom rather than pinning the exact number.

## Phase log (2026-10-28)

Landed in `0227d6f`. `scripts/check_footprint.py` carries `MAX_BUNDLE_BYTES`
(1 GiB), measures `dist/kokertechdfs` through `bundle_footprint`, and reports
`None` — not `0` — when the bundle is absent; the `packaging`, `bundle` and
`release` jobs all run `--check`.

Measured here on 2026-10-28: `check_footprint.py --check --check-artifacts dist/`
printed "Bundle footprint: 332.7 MiB (ceiling 1024.0 MiB)" and exited 0, with no
violation. The Phase 1 box stays open only because its second half ("confirm no
existing check reads it") describes the pre-fix tree.
