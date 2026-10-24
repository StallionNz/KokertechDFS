# Implementation Plan: Say five executive-seal tests, or name them

**Track:** the_changelog_counts_five_executive_tests_as_six_20261025
**Source finding:** SPEC-3 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Axis:** standards

## Phase 1: Confirm

- [ ] Count the executive-seal tests in `tests/unit/test_record_verdict_surfaces.py` and compare with the sentence at `CHANGELOG.md:48`.

## Phase 2: Change

- [ ] Replace the count in `CHANGELOG.md` with the five test names, which cannot drift out of step with the module.

## Phase 3: Verify

- [ ] `./.venv/Scripts/python.exe -m pytest tests/unit/test_record_verdict_surfaces.py -k executive --collect-only -q` lists exactly the names the entry now gives.
- [ ] Run `./.venv/Scripts/python.exe scripts/check_doc_paths.py`.

## Risks

- A named list is longer but stays true when a test is renamed only if the rename touches the changelog too; the count is the thing that silently rots.
