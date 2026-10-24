# Implementation Plan: Document `report integrity --check` in the shipped manual

**Track:** the_manual_omits_the_gating_flag_20261025
**Source finding:** SPEC-4 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Axis:** standards

## Phase 1: Confirm

- [ ] Re-read the manual's integrity section and the `--check` implementation in `dfs_headless_cli/report.py`; record the exact exit codes the code returns today.

## Phase 2: Change

- [ ] Add the `--check` invocation and its exit codes to the integrity section of `docs/USER_MANUAL.md`, beside the existing example.

## Phase 3: Verify

- [ ] `grep -n -- '--check' docs/USER_MANUAL.md` shows the new block.
- [ ] Run `./.venv/Scripts/dfs.exe report integrity --case-dir <case> --check; echo $?` once and compare with what the manual now states.
- [ ] Run `./.venv/Scripts/python.exe scripts/check_doc_paths.py`.

## Risks

- The manual ships in the frozen bundle, so a documented exit code that later changes makes the shipped help wrong until the next rebuild.
