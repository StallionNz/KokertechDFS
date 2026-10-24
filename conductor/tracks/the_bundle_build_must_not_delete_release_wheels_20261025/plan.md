# Implementation Plan: Stop the bundle build deleting unrelated dist/ artifacts

**Track:** the_bundle_build_must_not_delete_release_wheels_20261025
**Source finding:** REL-9 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write a test that calls `clean_dist` against a temp `dist/` holding a `.whl` and asserts the file survives; confirm it fails today.

## Phase 2: Change

- [ ] Clean only the spec's own output (`dist/kokertechdfs`), or refuse to wipe a `dist/` containing wheels or sdists unless `--force` is passed.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- A stale bundle directory must still be removed before analysis, or PyInstaller merges old and new files; narrow the deletion, do not skip it.
