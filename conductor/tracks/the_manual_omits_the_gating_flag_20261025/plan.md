# Implementation Plan: Document `report integrity --check` in the shipped manual

**Track:** the_manual_omits_the_gating_flag_20261025
**Source finding:** SPEC-4 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Axis:** standards

## Phase 1: Confirm

- [x] Re-read the manual's integrity section and the `--check` implementation in `dfs_headless_cli/report.py`; record the exact exit codes the code returns today.

## Phase 2: Change

- [x] Add the `--check` invocation and its exit codes to the integrity section of `docs/USER_MANUAL.md`, beside the existing example.

## Phase 3: Verify

- [x] `grep -n -- '--check' docs/USER_MANUAL.md` shows the new block.
- [x] Run `./.venv/Scripts/dfs.exe report integrity --case-dir <case> --check; echo $?` once and compare with what the manual now states.
- [x] Run `./.venv/Scripts/python.exe scripts/check_doc_paths.py`.

## Risks

- The manual ships in the frozen bundle, so a documented exit code that later changes makes the shipped help wrong until the next rebuild.

### Closed (2026-10-28)

The block had already landed at `docs/USER_MANUAL.md:954`; what it lacked was a
comparison with the command. `dfs_headless_cli/report.py:454` maps `verified` to
0, `invalid` to 2 and everything else to 1, echoes the verdict and an
`advisory: …` to stderr when the code is non-zero, and returns before any write or
registration.

Three cases, each built with `create_case_workspace` and run through
`.venv/Scripts/dfs.exe report integrity --case-dir <case> --check`:

| Case | Exit | Output |
|---|---|---|
| Artifact registered, untouched | 0 | stdout `case record: verified` |
| No artifacts registered | 1 | stderr `case record: empty`, then `advisory: No artifacts are registered in this case…` |
| Artifact modified after registration | 2 | stderr `case record: invalid`, then the advisory naming modified artifacts |

The documented table matches all three. Afterwards the case's manifest still held
one artifact and no report was registered, so "writes nothing and registers
nothing" holds too.
