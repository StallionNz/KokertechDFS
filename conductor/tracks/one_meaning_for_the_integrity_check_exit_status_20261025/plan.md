# Implementation Plan: Give `report integrity --check` one meaning for exit 1, or document both

**Track:** one_meaning_for_the_integrity_check_exit_status_20261025
**Source finding:** SPEC-8 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Axis:** spec

## Phase 1: Confirm

- [ ] Read `dfs_headless_cli/report.py` around the exit-code branch, the spec line, and the verification record in `conductor/tracks.md`; list every verdict the command can return and its code.

## Phase 2: Change

- [ ] Decide the contract — a distinct code for `empty`, or a documented "1 covers every verdict that is neither verified nor invalid" — and state it in the command help, the spec and `conductor/tracks.md`.

## Phase 3: Verify

- [ ] `./.venv/Scripts/dfs.exe report integrity --case-dir <empty-case> --check; echo $?` prints the documented code.
- [ ] Run the tests that cover `report integrity --check`.
- [ ] Run `./.venv/Scripts/python.exe scripts/check_doc_paths.py`.

## Risks

- Changing the code for `empty` breaks any caller that already treats 1 as "not verified"; documenting the existing behaviour is the cheaper side of the choice and must be made deliberately.
