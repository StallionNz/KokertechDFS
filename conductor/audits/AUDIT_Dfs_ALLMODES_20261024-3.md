# Audit: Dfs — all modes — 2026-10-24

**Scope:** the tracked tree at `0d1e7d1` — the modes whose artifact is normally
inline (`diff`, `spec`, `perf`, `ui`, `release`) collected in one file, as the
audit index requires. The `repo` and `security` passes have their own reports;
findings are referenced here by fingerprint and not counted twice.
**Source ref:** `0d1e7d1` on `main`; worktree clean before the run.
**Load assumed:** one examiner workstation per case, offline, single GUI
session; no concurrent clients, no server deployment.
**Method:** the same sweep and reading plan as the repo pass, plus timing
measurements, a release-gate check of every configured gate, a slice of the GUI
export flow, and one spec check against the active track list.

## Release gate: BLOCK

| Gate | Result |
|---|---|
| `pytest -q` (whole tree, GUI included, `integration` deselected) | exit 0; 1,977 collected, one skip |
| `ruff check .` | exit 0 |
| `ruff format --check .` | exit 0, 683 files |
| `ty check` | exit 0 |
| `scripts/check_footprint.py --check` | exit 0, 936 files, 9.7 MiB of a 40 MiB budget |
| `scripts/check_doc_paths.py` | exit 0 |
| CI (`ci.yml`) | three Python jobs, a Rust job, a Windows job and a packaging job, all reading real inputs; coverage floor 80% enforced |

The gates are green and none of them is a formality: the failure is one they
cannot see. `dfs forensics sqlite` changes the bytes of the file it analyses and
exits 0 (`e0fbe802`), so the release ships a tool that can invalidate its own
custody record. That is a `BLOCK` on its own.

**Blocking:** `e0fbe802` — evidence database modified by a read.
**Fix this sprint, not blocking:** `d6369bff` (capture records the constant
"Target Network"), `a5b7a46d` (high-risk action with no durable record),
`1511e36f` (SSID crashes the record write), `f6b80839` (dead `timeout_s`).

## Findings

This file collects the modes whose artifact is normally inline, so its findings
are the ones counted in the `repo` report. They are listed here by fingerprint so
a reader of this file alone can find them; they are not described twice.

| Fingerprint | Written up in | Mode it affects |
|---|---|---|
| `e0fbe802` | repo `[P1]`; security `[P1]` | release (blocking), spec (custody promise) |
| `d6369bff` | repo `[P1]` | spec (a changelog entry describes a fix not in the tree) |
| `a5b7a46d` | repo `[P1]`; security `[P1]` | release (audit trail of high-risk actions) |
| `1511e36f` | repo `[P2]` | release (a successful action ends in a traceback) |
| `f6b80839` | repo `[P3]` | — |

## `diff` — not run

No base was supplied and the request was a fresh pass over HEAD, so there is no
change set to review. Nothing in this report depends on a diff verdict.

## `perf` — measured, nothing to fix

Measured on this workstation (Windows, Python 3.14.0, `QT_QPA_PLATFORM=offscreen`
but no GUI started, idle machine, three runs each):

| Path | Time |
|---|---|
| `dfs --help` | 957 / 953 / 982 ms |
| `dfs --version` | 293 / 273 / 268 ms |
| `scripts/check_footprint.py --check` (936 files) | 375 ms |
| `import dfs_headless_cli.main` + render help, under `-X importtime` | ~1.40 s of cumulative import time |

The help page is still ~3.5× `--version`, and the import trace says where it
goes: `dfs.core.logging` completes at ~1.22 s cumulative, of which `structlog`
and its renderers are ~0.84 s; `dfs.core._case_store` follows at ~1.29 s,
`dfs.core.execution_policy` at ~1.31 s, and `dfs.core.plugin_loader` last at
~1.40 s. `-X importtime` inflates
wall time; the numbers are comparable to each other, not to the 960 ms above.

Worth considering, not a finding: help still pays for `plugin_loader` so that
installed plugin commands can appear in the list. Deferring that module's logging
and execution-policy imports would cut the largest remaining block, but it is a
core-module change with no demonstrated user cost — 1 s once per session — so it
stays advice, not work.

No performance claim is made about extraction, hashing or the Rust paths: none
was measured in this pass.

## `ui` — scoped review, no defects found in what was read

Read: the export flow (`kokertechdfs/ui/export_orchestrator.py` and
`export_dialog.py`) and the authorization log writer. Checked:

- An unreadable case manifest no longer yields three empty filter lists that read
  as "all": the dialog gets the reason and the operator must acknowledge an
  unfiltered bundle, and the export logs why. Good.
- A failed export surfaces the exception in a banner instead of a traceback, and
  a missing export result view does not turn a notification into a crash.
- The authorization log is written `0o600` inside a `0o700` directory, appended,
  never rewritten.

Not checked, and this is the gap: no GUI session was started, so no screen,
dialog, focus order or keyboard path was exercised, and no accessibility
property was inspected. A UI finding outside the export flow would not have been
seen.

## `spec` — one track verified, the rest not re-checked

`conductor/tracks.md` lists six active tracks from the third scan. Track 6 ("A
case bundle must be self-contained") was checked against the running code rather
than its plan: `dfs case register` refuses a path outside the case root by name,
and a bundle export of that case contains no external file. That acceptance
criterion holds.

The other five tracks were not re-verified in this pass, so nothing here should
be read as saying their criteria hold.

One spec-level defect, already counted as `d6369bff`: `CHANGELOG.md:1032` records
that a constant ESSID was removed "at all four construction sites", but the
deauthentication path still writes it (`dfs/modules/exploitation/wifi/handshake.py:335`).
A changelog entry that describes a fix the tree does not contain is worse than a
missing entry — it is the record the next reviewer trusts instead of reading the
code.

## Coverage

| Mode | What was actually covered |
|---|---|
| release | every gate in `ci.yml` by name and by running the local equivalents |
| perf | four measured paths, Windows-only, idle machine |
| ui | export flow and auth-log writer; no live interface |
| spec | 1 of 6 active tracks verified against code |
| diff | not applicable |

## Method and limits

- Sweep: `audit_sweep.py` — 1,956 files, 97,979,951 bytes.
- Timing: three runs per CLI path, wall clock from the shell, only the median
  reported; import attribution from `python -X importtime`.
- Limits: no GUI, no device, no tshark; timings are for this machine and were not
  compared against a second one; the Rust crate was not built or profiled here.

## The one thing

Do not ship a build whose own analysis command can rewrite the evidence file it
was pointed at; everything else in this pass is a record that says something
untrue, which is fixable in a sprint.

Verdict: block the release on `e0fbe802`, fix the three record defects next.
Not checked: the GUI as a user meets it, and five of the six active tracks.
