# Implementation Plan: Rewrite the track-scaffolding rule for the registry that exists

**Track:** the_rulebook_names_a_script_that_is_gone_20261025
**Source finding:** SPEC-2 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Axis:** standards

## Phase 1: Confirm

- [ ] Re-read rule 8 and search the tree once more for `scaffold_track`, `register_in_tracks_md` and the `## [ ] Track:` format; confirm all three are absent at HEAD.

## Phase 2: Change

- [ ] Rewrite `conductor/tool_use_rules.md` rule 8 around what exists: the directory convention, the hand-maintained table, and a directory-versus-row comparison as the check.

## Phase 3: Verify

- [ ] `test -f scripts/scaffold_track.py; echo $?` prints 1, which the rule now expects.
- [ ] Follow the rewritten rule once against `conductor/tracks.md` and confirm it would catch a missing row.
- [ ] Run `./.venv/Scripts/python.exe scripts/check_doc_paths.py`.

## Risks

- If a scaffolding script is restored later, the rule must name it again; write the rule so that a restored script is an addition, not a contradiction.
