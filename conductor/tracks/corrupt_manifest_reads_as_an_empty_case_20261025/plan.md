# Implementation Plan: Say the manifest is unreadable instead of rendering an empty case

**Track:** corrupt_manifest_reads_as_an_empty_case_20261025
**Source finding:** UI-9 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write the failing GUI test named in the finding's `Verify` line and confirm it fails for the stated reason.

## Phase 2: Change

- [x] Record a `manifest_error` on the parse failure and render "Manifest unreadable: <reason>" in the Artifacts and Jobs tabs instead of their empty-state labels.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; GUI tests need `QT_QPA_PLATFORM=offscreen`.

## Risks

- A missing manifest is a legitimate state (no case yet) and must keep its current message; only the unreadable path changes.

## Phase log (2026-10-26)

Landed in `974d02a` and never ticked. `_load_manifest` keeps the reason in
`self._manifest_error` (`JsonDecodeError: ...` or `OSError: ...`, and the shape
case where the file holds a list instead of an object), sets
`_integrity_state = "unreadable"` and skips the worker — there is nothing to
hash. The Artifacts tab's empty label switches to
`Manifest unreadable — artifacts were not loaded.`, the Jobs tab says the same
about jobs, and the Integrity tab renders its own `Manifest unreadable` body
with the reason instead of a zeroed table. A *missing* manifest still takes the
`not_loaded` path with its own message, as the Risks section requires.

Pinned by `tests/gui/test_manifest_viewer_integrity.py`:
`test_a_corrupt_manifest_is_unreadable_not_an_empty_case` (invalid JSON; the
worker is patched to raise if it is started) and
`test_no_manifest_is_reported_as_not_loaded_without_computing_a_report`.
