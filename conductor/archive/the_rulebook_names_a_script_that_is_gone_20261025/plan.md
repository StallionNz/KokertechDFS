# Implementation Plan: Rewrite the track-scaffolding rule for the registry that exists

**Track:** the_rulebook_names_a_script_that_is_gone_20261025
**Source finding:** SPEC-2 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Axis:** standards

## Phase 1: Confirm

- [x] Re-read rule 8 and search the tree once more for `scaffold_track`, `register_in_tracks_md` and the `## [ ] Track:` format; confirm all three are absent at HEAD.

## Phase 2: Change

- [x] Rewrite `conductor/tool_use_rules.md` rule 8 around what exists: the directory convention, the hand-maintained table, and a directory-versus-row comparison as the check.

## Phase 3: Verify

- [x] `test -f scripts/scaffold_track.py; echo $?` prints 1, which the rule now expects.
- [x] Follow the rewritten rule once against `conductor/tracks.md` and confirm it would catch a missing row.
- [x] Run `./.venv/Scripts/python.exe scripts/check_doc_paths.py`.

## Risks

- If a scaffolding script is restored later, the rule must name it again; write the rule so that a restored script is an addition, not a contradiction.

### Closed (2026-10-28)

Rule 8 had already been rewritten around the registry that exists: its title is
"A hand-written track registry loses entries when it is edited twice", the
procedure is create the directory, add the row, keep the two in step, and the
`scaffold_track.py` name survives only in the root-cause narrative that explains
what that script used to do. What was missing was a check that fails for the
stated reason. This pass tightened it from a bare slug match to the row's link:

```bash
for d in conductor/tracks/*/; do n=$(basename "$d"); grep -q "tracks/$n/" conductor/tracks.md || echo "missing: $n"; done
```

A bare `grep -q "$n"` was satisfied by the slug appearing anywhere in the file,
including a paragraph of prose — the silent pass the finding was about.

Evidence: `test -f scripts/scaffold_track.py` exits 1; a search for
`register_in_tracks_md()` and `## [ ] Track:` finds only the audit that reported
them, plus the rule's own history sentence; the tightened loop prints nothing
against `conductor/tracks.md` and prints
`missing: keep_evidence_copies_inside_the_case_20261025` against a copy of the
registry with that row removed.
