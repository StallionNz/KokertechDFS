# Implementation Plan: Hash evidence off the GUI thread in the manifest viewer

**Track:** hash_evidence_off_the_ui_thread_20261025
**Source finding:** PERF-1 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** measured 2026-10-26 — the dialog blocked for 8.4 s on a 2 GiB artifact.

## Phase 1: Measure

- [x] Build a case whose single artifact is a 2 GB file and time `ManifestViewer(case_dir)` offscreen; record the constructor time and whether the event loop is blocked. — **8,366.6 ms**, and yes: the constructor returned only after the whole SHA-256 read, so nothing else on the GUI thread ran.

## Phase 2: Change

- [x] Show the dialog immediately with the Integrity tab in a `checking…` state, run `case_integrity_report` on a worker thread (the status-bar pattern), fill the tab on completion, and keep the `unavailable` state and reason on failure.

## Phase 3: Verify

- [x] Re-measure with the same 2 GB case; record the after number beside the before number. — **27.5 ms** to a built, shown dialog in `checking`; the same report completed **7,976 ms** later and rendered `custody: verified`.
- [x] Run the GUI tests that cover the manifest viewer, then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- The repo has one documented Qt teardown race already: a worker that outlives the dialog aborts the interpreter. The worker must be joined or retained on close, and must not touch widgets after the dialog is closed.

## Phase log (2026-10-26)

Landed in `974d02a` and never ticked. `_compute_integrity_report` is a module
function taking `(case_dir, queue)`, never the dialog, so a worker frame cannot
keep the dialog — and its `QTimer` — alive after the window closes;
`_deliver_integrity` collects the result on a 25 ms timer owned by the dialog,
and `reject`/`closeEvent` join the thread. The five states (`not_loaded`,
`checking`, `ok`, `unavailable`, `unreadable`) keep a failed report's reason
instead of zeroing the counts.

Pinned by `tests/gui/test_manifest_viewer_integrity.py`:
`test_the_dialog_opens_before_the_integrity_report_finishes`,
`test_a_computed_report_still_renders_the_numeric_table`,
`test_a_report_that_raised_is_rendered_as_unavailable` and
`test_closing_the_dialog_joins_the_integrity_worker`.

## Measurement (2026-10-26)

Same seeded case both sides: `create_case_workspace`, one 2 GiB sparse file
registered through `register_case_artifact`, dialog built offscreen. The before
column comes from a worktree at `974d02a~1` (the code the finding was written
against); the after column is the current tree. Timer started before the
constructor and stopped when it returned; for the after column the
`checking → ok` time is reported separately.

| Quantity | before (`974d02a~1`) | after |
|---|---|---|
| constructor to a usable dialog | 8,366.6 ms (blocked) | **27.5 ms** (`checking`) |
| verdict on screen | at return | 7,976 ms after return |

The hash still costs ~8 s; it now costs them on a worker while the operator
reads the tabs, instead of before the window exists.
