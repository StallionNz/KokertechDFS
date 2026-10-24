# Implementation Plan: Quote the gate result the command produces today, or drop the transcript

**Track:** the_documented_gate_totals_are_stale_20261025
**Source finding:** SPEC-5 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Axis:** standards

## Phase 1: Confirm

- [ ] Run `./.venv/Scripts/python.exe scripts/check_python_floor.py -- -q` and record the totals, the skip count and the exit status.
- [ ] Find every place the old figures are quoted, including `conductor/tracks.md`.

## Phase 2: Change

- [ ] Update the quoted totals and their date in `AGENTS.md`, `conductor/tech-stack.md` and `conductor/tracks.md`, or replace the transcript with the command and one sentence that it is green.

## Phase 3: Verify

- [ ] The command still prints the totals the documents state.
- [ ] Run `./.venv/Scripts/python.exe scripts/check_doc_paths.py`.

## Risks

- A transcript rots again the moment the suite grows; if the totals stay, they need their date so a reader can judge them.
