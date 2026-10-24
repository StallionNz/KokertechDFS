# Implementation Plan: Hash evidence off the GUI thread in the manifest viewer

**Track:** hash_evidence_off_the_ui_thread_20261025
**Source finding:** PERF-1 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** unmeasured — measure first.

## Phase 1: Measure

- [ ] Build a case whose single artifact is a 2 GB file and time `ManifestViewer(case_dir)` offscreen; record the constructor time and whether the event loop is blocked.

## Phase 2: Change

- [ ] Show the dialog immediately with the Integrity tab in a `checking…` state, run `case_integrity_report` on a worker thread (the status-bar pattern), fill the tab on completion, and keep the `unavailable` state and reason on failure.

## Phase 3: Verify

- [ ] Re-measure with the same 2 GB case; record the after number beside the before number.
- [ ] Run the GUI tests that cover the manifest viewer, then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- The repo has one documented Qt teardown race already: a worker that outlives the dialog aborts the interpreter. The worker must be joined or retained on close, and must not touch widgets after the dialog is closed.
