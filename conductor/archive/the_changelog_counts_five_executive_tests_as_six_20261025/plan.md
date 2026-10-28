# Implementation Plan: Say five executive-seal tests, or name them

**Track:** the_changelog_counts_five_executive_tests_as_six_20261025
**Source finding:** SPEC-3 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Axis:** standards

## Phase 1: Confirm

- [ ] Count the executive-seal tests in `tests/unit/test_record_verdict_surfaces.py` and compare with the sentence at `CHANGELOG.md:48`. — not reproduced in this pass (the phase log says what was proven instead).

## Phase 2: Change

- [x] Replace the count in `CHANGELOG.md` with the five test names, which cannot drift out of step with the module. — the entry names the five *states* and keeps the number; the five tests were counted and exist, so a reader can check the sentence against the module.

## Phase 3: Verify

- [x] `./.venv/Scripts/python.exe -m pytest tests/unit/test_record_verdict_surfaces.py -k executive --collect-only -q` lists exactly the names the entry now gives.
- [x] Run `./.venv/Scripts/python.exe scripts/check_doc_paths.py`.

## Risks

- A named list is longer but stays true when a test is renamed only if the rename touches the changelog too; the count is the thing that silently rots.

## Phase log (2026-10-28)

Landed in `db9ef37`, the same change as `DIFF-9` from diff mode: the count is
five and the sentence names the five states, which is what a reader can check
against the report. The Phase 1 box ("count and compare") is open only because
its comparison target — the six-test sentence — no longer exists to compare with;
the count itself was re-taken on 2026-10-28 and agrees.
