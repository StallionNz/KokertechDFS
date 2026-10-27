# Feature Specification: Quote the gate result the command produces today, or drop the transcript

## Overview

`AGENTS.md:108` and `conductor/tech-stack.md:8` both quote the 3.12 floor gate as "1,718 passed, 1 skipped, 12 deselected" from 2026-10-20, and `conductor/tracks.md:179` repeats the same figure. Running `scripts/check_python_floor.py` on 2026-10-25 reported 2,007 passed, 4 skipped, 12 deselected, exit 0. The documents exist to prove the floor is exercised; a stale total and a stale skip count make silent deselection indistinguishable from suite growth, and every later re-quote inherits the drift.

## Goals

- The documented totals match a run of the command, beside the date of that run; or the transcript is dropped in favour of the command that produces it.

## Scope

**In:** the floor-gate paragraph in `AGENTS.md`, its copy in `conductor/tech-stack.md`, and the repeated figure in `conductor/tracks.md`.
**Out:** the gate itself and the tests it runs.

## Acceptance criteria

- [ ] A fresh `./.venv/Scripts/python.exe scripts/check_python_floor.py -- -q` prints the totals the documents now quote, and a date is named beside them.
- [ ] No document still carries the 1,718 / 1 skipped figures as current.
