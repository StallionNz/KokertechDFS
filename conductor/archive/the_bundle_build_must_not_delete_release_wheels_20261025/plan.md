# Implementation Plan: Stop the bundle build deleting unrelated dist/ artifacts

**Track:** the_bundle_build_must_not_delete_release_wheels_20261025
**Source finding:** REL-9 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write a test that calls `clean_dist` against a temp `dist/` holding a `.whl` and asserts the file survives; confirm it fails today. — not reproduced in this pass (the phase log says what was proven instead).

## Phase 2: Change

- [x] Clean only the spec's own output (`dist/kokertechdfs`), or refuse to wipe a `dist/` containing wheels or sdists unless `--force` is passed.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- A stale bundle directory must still be removed before analysis, or PyInstaller merges old and new files; narrow the deletion, do not skip it.

## Phase log (2026-10-28)

Landed in `db9ef37`. `packaging/clean_dist.py` removes only the names a spec
writes (`clean_dist(root, outputs=("kokertechdfs",))`), so a wheel or sdist built
into `dist/` is no longer build output.

Pinned by `tests/unit/test_packaging_specs.py`:
`test_clean_dist_keeps_release_artifacts_beside_the_bundles` (the wheel and the
sibling bundle survive, only the named output goes) and
`test_clean_dist_removes_both_bundles_by_default` (a stale bundle is still
deleted, which the Risks section required). The Phase 1 box stays open: the test
exists, but this pass did not watch it fail against the old wipe-everything code.
