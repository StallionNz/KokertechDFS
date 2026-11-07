# Agent Instructions — READ THIS FIRST

You are the AI agent working on **Dfs (KokertechDFS)** — an offline Android
forensics engine: Python engine (`dfs/`) + Rust native extension (`dfs-core/`,
built by maturin as `dfs.dfs_core`), with a PySide6 desktop GUI
(`kokertechdfs/`), a Rust TUI (`dfs-tui/`), a Click headless CLI
(`dfs_headless_cli/`) and a PowerShell module (`scripts/Dfs.psm1`).

Before any tool call, **consult the full rulebook**:
[`conductor/tool_use_rules.md`](conductor/tool_use_rules.md) — every rule there
was distilled from a real failure in this repo's session history. It is the
authority. Then read [`conductor/tech-stack.md`](conductor/tech-stack.md) and
[`conductor/workflow.md`](conductor/workflow.md), and the active track before
implementing.

## Core Rules

1. **Anchor every file operation to the workspace root** (`C:/Projects/Dfs`).
   Never probe parent or external drive roots.
2. **Use the project virtualenv**: `./.venv/Scripts/python.exe`, never a bare
   `python` from `PATH`. On this machine the venv is Python 3.14.0.
3. **Write the test first.** It must fail for the stated reason before you
   implement. Do not skip, weaken or delete an assertion to make a check pass.
4. **Never encode "failed" as "empty".** This product's central correctness
   property is that an acquisition failure is distinguishable from absent
   evidence. Result types must be able to express `ok` / `empty` / `failed`.
5. **Consult `conductor/tracks.md` and the active track plan** before
   implementing; update the plan's checkboxes as you complete tasks, not in a
   batch at the end.
6. **Do not hand-edit generated files** (`action_field_specs.py`,
   `action_capability_catalog.py`, the frida `java-bridge-preamble.js`,
   `dfs-core/fuzz/corpus/`). Change the source of truth, or record the version
   and recipe. Each has a `--check` guard in CI.
7. **Keep the Python↔Rust contract in sync** — `dfs/dfs_core.pyi` and the Rust
   `#[pyfunction]` registrations must match exactly (52/52 today).
8. **Commit after each task** with a conventional message; record user-facing
   changes under `## [Unreleased]` in `CHANGELOG.md`.
   *Note: a local repository was restored on 2026-10-20 — branch `main`, a
   whole-tree baseline commit, and **no remote configured**. Commit locally;
   never push without being asked.*

## Finishing a task

A task is done when an artifact says so, not when the diff looks right. Every
final answer states three things, in this order:

- **Verified** — the command that ran, its exit status, and what it proves.
- **Not run** — checks that were skipped, and why they could not be affected.
- **Limitations** — what remains unchecked, or needs a human in front of it.

Start a session with `./.venv/Scripts/python.exe scripts/agent_doctor.py`. It
prints the interpreter, git state, Rust toolchain, whether the shipped bundle
predates the native extension, and all three guards below — the facts a session
otherwise spends its first rounds rediscovering. Add `--full` for the two
expensive ones (the extension imports, and the `gui` marker is a real boundary).

To pick a targeted test run instead of guessing or running everything:
`./.venv/Scripts/python.exe scripts/which_tests.py dfs/core/case.py` lists the
tests that **import**, **tag**, **name** or **path-reference** it, with the
reason printed per file. When a test covers a module without importing it —
through a fixture, a subprocess, or another package's public API — record that
in the test file as `# covers: dfs.core.case`. That tag is the channel an
import cannot express, and it is the only one that survives a refactor which
moves the import into a helper.

It is a lookup, not proof of coverage: dynamic imports, patch-by-string and
indirect suites stay invisible, which is why an empty result says "check by
hand" rather than "no test covers this".

Three cheap guards keep the written record honest. Run them after editing docs,
skills, scripts or tracks:

```bash
./.venv/Scripts/python.exe scripts/check_doc_paths.py      # cited paths exist, lines in range
./.venv/Scripts/python.exe scripts/check_agent_assets.py   # skill frontmatter and references resolve
./.venv/Scripts/python.exe scripts/check_track_registry.py # registry counts match the plans
```

`check_doc_paths.py` covers living documentation — `README.md`, this file,
`docs/`, `conductor/*.md` and active tracks. `CHANGELOG.md`, the scan reports
and `conductor/archive/` are history: a citation to a file deleted after the
entry was written was true when written, so they are exempt by design. The
checker verifies the floor (the path exists, the line is inside the file), not
that the cited line says what the sentence claims — see rule 5 of
[`conductor/tool_use_rules.md`](conductor/tool_use_rules.md).

`.agents/` is gitignored, so `check_agent_assets.py` has nothing to check in a
clean checkout; it is a local guard for machine-local skills, not a CI gate.

`check_track_registry.py` recomputes each set's counts in
[`conductor/tracks.md`](conductor/tracks.md) from its plans' checkboxes and
fails on a heading that disagrees, on a heading with no counts to check, on a
track directory with no row, and on a row with no directory. `open of N` may not
absorb a plan whose only unticked box is a manual checkpoint: that count read
"7 open of 8" as correct while five of the seven had landed.

## Checking the declared Python floor (`requires-python = ">=3.12"`)

The venv above is 3.14, so it cannot settle the floor claim, and GUI thread
failures only show up when the whole tree runs in one interpreter. One command
keeps the side-by-side 3.12 environment (`.venv-312/`, gitignored), installs into
it and runs the gate:

```bash
./.venv/Scripts/python.exe scripts/check_python_floor.py
```

It reuses the environment between runs, refuses to test on anything but 3.12,
and turns each setup failure into the fix (uv missing, `uv python install 3.12`,
and the maturin/`CARGO` PATH trap). `--recreate` rebuilds the environment; add
`-- <pytest args>` to run a subset, e.g. `-- tests/gui -q`. Exit codes: `0` gate
passed, `1` pytest failed, `2` the environment could not be prepared.

A GUI module that passes alone but kills the process during a full run is a
teardown race in the widget, not an interpreter incompatibility — fix the
widget. Re-quote a total only from a run of the command, never by adding the
number of tests a change appears to introduce, and never by repeating an older
figure.

Verified 2026-11-07 on Python 3.12.10 with the command above: **2,463 passed,
4 skipped, 12 deselected (the `integration` marker), exit 0.**

It was red earlier the same day, and the reason is worth keeping. pytest died with
`Windows fatal exception: access violation` about 3% into the GUI tests — once
inside `tests/gui/test_case_record_surface.py`, once inside
`tests/gui/test_device_panel.py` — always with a background reader thread alive
while the main thread was in `processEvents()`. Each file passed alone under 3.12,
and `tests/gui` passed under 3.14 with the same PySide6 6.11.2. The collector was
the cause, not the pollers: the eight GUI modules that reproduced it ran 6/6 clean
with `gc.disable()` and died 6/6 with it enabled. A PySide6 wrapper freed by the
cyclic collector on a worker thread deletes its C++ object off the thread that
owns it, and the next `processEvents` walks the freed widget.
`tests/gui/conftest.py` answers that by collecting on the event-loop thread
(`_free_qt_garbage_once_on_the_event_loop_thread`), so that garbage cannot be
freed by the next test's worker. Quote totals only from a run of the command,
never by adding the number of tests a change appears to introduce.

Collecting after *every* test turned out to be red in a second way, and the
reason is worth keeping too. On 2026-11-07 the same gate died with `Windows fatal
exception: code 0xc0000374` (heap corruption) at 11–16% of the run, inside the
teardown `gc.collect()`, at a different test each time. Bisected under 3.12.10:
`pytest tests/gui` passed, `pytest tests/gui tests/unit -m gui` passed, `pytest
tests -m gui` died 3/3, and `PYTHONMALLOC=debug` reported nothing — the corrupt
block is C++ heap, freed through a PySide6 wrapper, and the extraction is what
tips it. Disabling the collector for the run and collecting once at the end
passed that same set, so the fixture now does exactly that: `gc.disable()` for
the session, one `gc.collect()` on the event-loop thread after the last test.
Explicit `gc.collect()` calls in tests still run. What this does not settle is
*which* object graph is freed when the heap notices; the deferral removes the
crash, and it is recorded as a deferral, not as a fixed lifetime bug.
