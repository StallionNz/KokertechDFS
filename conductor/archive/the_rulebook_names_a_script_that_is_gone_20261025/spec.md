# Feature Specification: Rewrite the track-scaffolding rule for the registry that exists

## Overview

Rule 8 in `conductor/tool_use_rules.md:120` is titled for `scaffold_track.py` and tells the reader to verify `tracks.md` with `grep -c '^## \[ \] Track:' conductor/tracks.md`. There is no scaffold script under `scripts/` (the rule names one), no `register_in_tracks_md()`, and no `## [ ] Track:` row anywhere: tracks are directories under `conductor/tracks/<slug>_<date>/` and `tracks.md` is a hand-maintained Markdown table. An agent that follows the rule finds no script, then either hand-edits the table the rule warns against or invents a script with different behaviour, and the check it is told to run reports success while checking nothing.

## Goals

- Rule 8 states the procedure that exists today: create the directory by hand, add the row to the table, and keep the two in step.
- The rule's check compares directories against rows, so an empty result means a real mismatch rather than a silent pass.

## Scope

**In:** rule 8 of `conductor/tool_use_rules.md`.
**Out:** the other rules, the layout of `tracks.md`, and any scaffolding script — restoring one is a separate decision this track does not take.

## Acceptance criteria

- [ ] `test -f scripts/scaffold_track.py; echo $?` exits 1, and the rule presents that as the expected fact rather than naming a missing script.
- [ ] The rule names a check that fails when a track directory has no row, and says how to repair it.
