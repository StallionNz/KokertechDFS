# Implementation Plan: Quote the gate result the command produces today, or drop the transcript

**Track:** the_documented_gate_totals_are_stale_20261025
**Source finding:** SPEC-5 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Axis:** standards

## Phase 1: Confirm

- [x] Run `./.venv/Scripts/python.exe scripts/check_python_floor.py -- -q` and record the totals, the skip count and the exit status.
- [x] Find every place the old figures are quoted, including `conductor/tracks.md`.

## Phase 2: Change

- [x] Update the quoted totals and their date in `AGENTS.md`, `conductor/tech-stack.md` and `conductor/tracks.md`, or replace the transcript with the command and one sentence that it is green.

## Phase 3: Verify

- [x] The command still prints the totals the documents state.
- [x] Run `./.venv/Scripts/python.exe scripts/check_doc_paths.py`.

## Risks

- A transcript rots again the moment the suite grows; if the totals stay, they need their date so a reader can judge them.

### 2026-10-28: the transcript is dropped, because the gate is red

The command was run as Phase 1 asks, and it produced no totals:

```text
$ ./.venv/Scripts/python.exe scripts/check_python_floor.py -- -q
... Windows fatal exception: access violation ...
python floor check: the 3.12 gate failed (pytest exit 3221225477).
FLOOR EXIT=139
```

Two more runs reproduced it: at `tests/gui/test_case_record_surface.py` and, on a
`tests/gui`-only run, at `tests/gui/test_device_panel.py` — both about 3% in, both
with a background reader thread alive while the main thread was inside
`processEvents()`. Each of those files passes on its own under 3.12, and
`tests/gui` is green under 3.14 with the same PySide6 6.11.2, so this is an
ordering race between the raw-thread-plus-`QTimer` pollers and the 3.12 event
loop — the case `AGENTS.md` already describes as a teardown race in the widget.

So Phase 2 took the spec's second branch: the totals are gone rather than
re-quoted. `AGENTS.md`, `conductor/tech-stack.md` and the Rank 2 bullet in
`conductor/tracks.md` now carry the command, the date of this attempt and what it
produced.

One box stays open on purpose: "The command still prints the totals the documents
state". The documents now state none, and the gate does not pass, so there is
nothing to tick — quoting 2,007 passed would be a claim no run supports today.

### Green again (2026-10-28)

The crash this track ran into was not a test failure; it was the interpreter
dying, and it is fixed in `tests/gui/conftest.py` (the cyclic collector now runs
on the event-loop thread, so a worker thread cannot free a Qt wrapper). With that
in place the command produces totals again:

```text
$ ./.venv/Scripts/python.exe scripts/check_python_floor.py
2189 passed, 4 skipped, 12 deselected, 1 warning in 308.50s (0:05:08)
gate exit 0
```

2,189 passed, 4 skipped, 12 deselected on Python 3.12.10 — the figure `AGENTS.md`,
`conductor/tech-stack.md` and the Rank 2 bullet in `conductor/tracks.md` now quote
beside the date. The box that stayed open when the gate was red is the one this
closes: a run of the command now prints what the documents state.
