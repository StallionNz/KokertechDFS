# Feature Specification: Tie each job row to its own run, not to its action id

## Overview

`kokertechdfs/ui/main_window.py:833` stores `self._active_job_map[action_id] = job_id` and pops with `self._active_job_map.pop(action_id, action_id)` when a job finishes. Two windows whose actions share an id run `device.info` concurrently; the second start overwrites the first's mapping, the first finish marks the second row complete, and the second finds nothing — one row stays RUNNING with a duration that keeps counting.

## Goals

- Every started run has its own identity from start to finish, so each monitor row reaches a terminal state and each result lands on its own row.

## Scope

**In:** `kokertechdfs/ui/main_window.py`, the start/finish signals, and `tests/gui/test_gui_enhancements.py`.
**Out:** the job monitor's rendering and the engine's job records.

## Acceptance criteria

- [ ] `tests/gui/test_gui_enhancements.py` registers two runs sharing one action id and asserts both rows reach a terminal state.
- [ ] A result updates only the row of the run that produced it.
- [ ] The map no longer falls back to popping the action id.
