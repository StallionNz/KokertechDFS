# Implementation Plan: The record verdict must reach every surface

Two phases: first make the verdict honest and give it an exit code, then put it on every surface
that already presents a case's integrity. Source: `SCAN_REPORT_Dfs_20261021.md` §6 F-2, F-5, F-8,
F-9, F-11.

## Phase 1: The verdict and the exit code

- [x] Task: Add a distinct state for an inventory with nothing in it, so
      `dfs/core/_case_reporting.py:274` stops returning `verified` for `artifact_count: 0`, and
      choose the advisory wording that says there is nothing to verify.
- [x] Task: Change `kokertechdfs/exports.py:195` to default to `{"status": "unknown"}` and let only
      a verification run set any other value.
- [x] Task: Add `--check` to `report integrity` in `dfs_headless_cli/report.py`: exit `0` for
      `verified`, `1` for `unverified`, `2` for `invalid`, advisory to stderr, unchanged output and
      artifact registration otherwise.
- [x] Task: Write the tests that fail first — empty-inventory verdict, export default, and all three
      exit codes — and confirm they fail before the implementation lands.
- [ ] Task: Conductor - User Manual Verification 'Phase 1: The verdict and the exit code' (Protocol in workflow.md)

## Phase 2: Every surface shows it

- [x] Task: Render the record verdict beside the custody badge in
      `dfs/modules/reporting/html_report.py:2528` as a second badge, and add
      `case_record_status` to the comparison rows at `dfs/modules/reporting/context.py:1030`.
- [x] Task: Print the record verdict in `_render_integrity_text` (`dfs_headless_cli/report.py:168`)
      next to the existing audit-trail line.
- [x] Task: Show `AuthLogRead.status` and `broken_at` in the GUI case panel with an accessible status
      line, following the pattern the flag control already uses.
- [x] Task: Add the surface tests against one shared broken-record fixture — HTML page, comparison
      row, text output, GUI status — so every surface is proven on the same defect.
- [x] Task: Update `CHANGELOG.md` under `## [Unreleased]` and the integrity section of the module
      reference if the keys it documents change.
- [ ] Task: Conductor - User Manual Verification 'Phase 2: Every surface shows it' (Protocol in workflow.md)

## Verification record (2026-10-21)

Implementation, phase 1: `dfs/core/_case_reporting.py` gains an `empty` verdict for an inventory with
no artifacts (with its own advisory) and treats an unavailable event chain as `unverified` for an
empty inventory as well as a verified one; `kokertechdfs/exports.py` defaults a missing verification
to `unknown`; `report integrity --check` prints the verdict and exits 0 / 1 / 2.

Implementation, phase 2: `dfs/modules/reporting/html_report.py` carries `record_status` into the
evidence-chain payload (with an `unknown` default for the empty payload),
`dfs/templates/executive_report.html` renders it as a second badge, `dfs/modules/reporting/context.py`
adds the comparison row, `_render_integrity_text` prints `- Case record:`, and the GUI shows
`AuthLogRead.status`/`broken_at` in `kokertechdfs/ui/status_bar.py`'s new record label, refreshed by
`MainWindow._case_record_state` on case switch and on status refresh.

Checks run on 2026-10-21, all green:

- `pytest tests/unit/test_case_event_chain.py tests/unit/test_record_verdict_surfaces.py
  tests/unit/test_report_cli.py -q` → 21 passed.
- `pytest tests/unit/test_reporting_html.py -k evidence_chain -q` → 7 passed.
- `pytest tests/gui/test_case_record_surface.py -q` → 5 passed.
- `pytest tests/unit tests/modules -m "not integration" -q` → exit 0; `pytest tests/gui -q` → exit 0.
- `ruff check .`, `ruff format --check .`, `ty check` → clean.
- Three of the new tests fail against the previous `_case_reporting.py`, `exports.py` and
  `report.py` (restored from `HEAD` and re-run: 3 failed, exit 1), so they pin the defects.

Deviations from the spec:

- `--check` writes nothing and registers nothing. The acceptance criterion allowed the existing
  behaviour to continue; making the gate form mutate the inventory it verifies would re-introduce a
  defect this project has already fixed once (a verification that edits the record it checks).
- The GUI surface is the status bar's record label (`record ok` / `record failed at #N`, accessible
  name `Case record: …`) rather than a panel in the case dialog: the status bar already carries the
  case id and is visible in every module window, so the verdict is not one click away.
- `custody_chain_status` gains a fifth value, `empty`. It is not merged into `unverified`, because
  "nothing to verify" and "something failed to verify" are the two facts this track exists to keep
  apart.

Exit codes through the real entry point (not only `CliRunner`), 2026-10-21: a verified case returned 0
with `case record: verified`; a case with one deleted event returned 2 with `case record: invalid`; an
empty inventory returned 1 with `case record: empty` and the "nothing to verify" advisory. In all
three cases `reports/` stayed empty and the artifact count was unchanged, which is the "writes
nothing" half of the deviation above.

Known limitation, measured — **closed on 2026-10-22, see the record below**: the status-bar
refresh read and verified the whole auth log on the UI thread when the case changed or the window
refreshed. A 5,000-record trail (1.7 MiB) took 0.101 s; the cost grows linearly with the trail, so
a case with tens of thousands of authorisation records would show a perceptible pause on switch.

Manual verification still required: open a case whose `logs/auth.jsonl` has one edited record in the
desktop app and confirm the status bar reads `record failed at #1`, then generate a technical report
and confirm the evidence-chain tab shows `Case record: invalid` beside `Chain of custody: verified`,

## Verification record (2026-10-22) — the verdict off the UI thread

Implemented: `kokertechdfs/ui/record_verifier.py` — `RecordVerifier` runs `read_auth_records` on a
worker thread and puts `(generation, case_dir, status, broken_at)` on a plain `queue.Queue`; a 25 ms
`QTimer` drains it on the event-loop thread and emits `verified`. The worker touches no Qt object,
which is the `DevicePoller` shape this tree already settled on after a raw-thread signal emission
crashed the interpreter under 3.12. `MainWindow._refresh_case_record` shows
`record checking…` and starts a read; `_on_record_verified` applies an answer only when its
generation is current **and** its case root matches the active case. `StatusBar.update_case_record`
gained the `checking` state. `MainWindow.shutdown` joins an in-flight read.

Measured on one 5,000-record case, offscreen Qt, this machine:

| Operation | Inline read (before) | Worker read (after) |
|---|---|---|
| window construction | 174.9 ms | 49.0 ms |
| switch out and back | 106.0 ms | 1.4 ms, label `record checking…` |
| verdict visible | at once (blocking) | 203.6 ms later, off-thread |

Failing-first evidence:

- With the read re-inlined into `_refresh_case_record`,
  `test_the_verdict_is_read_off_the_ui_thread` and
  `test_switching_into_a_case_does_not_wait_for_the_read` fail (`the switch blocked for 401 ms`).
- With both the generation check and the case-root comparison disabled,
  `test_a_verdict_for_the_previous_case_is_dropped` fails with `'record failed at #1' == 'record
  ok'` — the late answer to case A painted over case B. With either guard alone it passes, which is
  why the test pins the pair rather than one mechanism.

Checks run on 2026-10-22, all green:

- `pytest tests/gui/test_case_record_surface.py` → 9 passed (5 existing surface tests, 1 new
  `checking` state test, 3 new threading tests).
- `pytest tests/gui` → exit 0 (all 379 GUI tests, including the full suite's teardown checks — no
  `QThread` destruction, because the worker is a `threading.Thread`).
- `pytest tests/unit tests/modules -m "not integration"` → exit 0.
- `ruff check .`, `ruff format --check .` (649 files), `ty check` → clean.

Residual: the verdict arrives up to ~200 ms after the switch instead of at the same instant, which
is the point — the window stays responsive and the label says it is working. A read is still started
on every grid refresh (`_populate_grid`), so a burst of refreshes starts one read per refresh; the
generation guard discards all but the newest answer, at the cost of some redundant hashing on a very
large trail. Not coalesced here, and recorded rather than left implicit.

Manual verification still required: switch between two cases in the desktop app and confirm the
status bar reads `record checking…` briefly and then the new case's verdict, never the previous
one's.

## Out of scope

Merging `custody_chain_status` and `case_record_status`; a new verification command; any change to
how the event chain is computed or how an artifact hash is taken.

## Closure record (2026-10-24) — archived

Re-checked end to end through the installed `dfs` entry point, on a case created outside the
repository (`C:/tmp/trackcheck`):

- no artifacts → `case record: empty`, the "nothing to verify" advisory on stderr, exit `1`;
- one registered in-case artifact → `case record: verified`, exit `0`;
- the same artifact overwritten after registration → `case record: invalid`, exit `2`;
- `report integrity --format text` writes `- Custody chain: invalid` beside `- Case record: invalid`.

`kokertechdfs/exports.py` still defaults a missing verification to `{"status": "unknown"}`;
`pytest tests/unit/test_record_verdict_surfaces.py tests/unit/test_case_event_chain.py
tests/unit/test_report_cli.py` → exit 0; `pytest tests/gui/test_case_record_surface.py` → 9 passed
offscreen, including the `checking` state and the previous-case guard.

The manual checkpoint stays open: no human opened the desktop app, so the status-bar verdict and the
evidence-chain badge are proven by the offscreen suite and by the CLI runs above rather than by eye.
That is recorded as an open limitation in `conductor/tracks.md`.

## Manual checkpoint (2026-10-24) — run through the desktop app

The checkpoint above was performed by launching the shipped entry point
(`kokertechdfs.launcher.main`) with `QT_QPA_PLATFORM=offscreen` and `DFS_CONFIG` pointing at a
throwaway `dfs.toml` whose `active_case_id`/`active_case_dir` named a case outside the repository.
Nothing in the package was patched: the splash, the catalog worker, `restore_active_case`,
`RecordVerifier` and its 25 ms timer are the shipped ones. The one substitution is
`QApplication.exec`, which pumped the event loop so the status bar could be read from the live
window; the process exited 0.

- Case A — one intact artifact and a 2,000-record `logs/auth.jsonl` whose first record was
  edited. The app restored it from the config: the label went `''` → `record checking…` at
  772.4 ms → `record failed at #1` at 815.1 ms, accessible name `Case record: record failed at
  #1`.
- Switch to case B (intact trail): `restore_active_case` returned in 0.9 ms with the label
  already reading `record checking…`, and `record ok` arrived 38 ms later. No sample after the
  switch read `record failed at #1`, so the previous case's verdict never painted over.
- Report: `dfs report generate --template executive` for case A (one intact artifact, one
  deleted store event) renders `Chain of custody: verified` beside `Case record: invalid` on
  the `chain` tab.

The checkpoint says "technical report"; the tab it names belongs to the executive template.
At the time of that run the technical template (`--template technical`, the CLI default) had no
chain tab and no verdict badges — the deleted event reached it only as the advisory `The case
audit trail does not verify: previous-hash-mismatch.` below a seal whose heading read
**Forensic Cryptographic Integrity Verified**. Recorded then as a gap.

### The gap closed (2026-10-24)

The technical seal now renders both verdict badges from `integrity.summary` — the same values the
executive `chain` tab reads — so a case whose trail no longer verifies shows
`Chain of custody: verified` beside `class="badge critical">Case record: invalid` inside the seal
itself, in the report `report generate` writes by default. Written failing-first as
`test_the_technical_report_carries_both_verdicts` (`tests/unit/test_record_verdict_surfaces.py`),
which renders `technical_report.html` for a case with a deleted event and failed on its first
assertion against the previous template; re-checked by regenerating the technical report through
the installed `dfs` entry point.

The wording followed on the same day: the seal heading no longer reads **Forensic Cryptographic
Integrity Verified**, which described the artifact hashes while a record verdict sat under it. It
now names what the seal actually checked — `Artifact Hashes Verified`, `Artifact Hash Mismatch`, `No
Artifact Hashes to Verify` for an empty inventory, and `Artifact Hashes Not Verified` when no
integrity report was produced — leaving the case-level verdicts to the badges. Pinned by four tests
in `tests/unit/test_record_verdict_surfaces.py` and read back from a report generated by `dfs
report generate`.
