# Implementation Plan: Show which archived acceptance criteria were actually met

**Track:** archived_specs_must_show_which_criteria_were_met_20261025
**Source finding:** SPEC-1 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Axis:** standards

## Phase 1: Confirm

- [ ] Re-read each of the five `spec.md` criteria lists beside its track's `## Closure record (2026-10-24)` and confirm the gap still exists at HEAD.
- [ ] List the criteria the closure record does not name, so they can stay unticked rather than being ticked in a batch.

## Phase 2: Change

- [ ] In each of the five `conductor/archive/<track>/spec.md`, tick the criteria the closure record verified and leave the rest unticked with a pointer to the plan's limitations section.

## Phase 3: Verify

- [ ] `grep -c '^- \[x\]' conductor/archive/*/spec.md` shows the five tracks with non-zero counts.
- [ ] Run `./.venv/Scripts/python.exe scripts/check_doc_paths.py`.

## Risks

- A tick asserts the criterion was proven; a criterion the closure record only partly exercised must stay unticked, or the archive starts overstating again.
