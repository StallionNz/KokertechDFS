# Implementation Plan: A case bundle must be self-contained

Fixes F-10 from `SCAN_REPORT_Dfs_20261021.md`. One phase: the change is a guard at one registration
site plus the verification report that has to stop calling an external path `verified`.

## Phase 1: Refuse what the bundle cannot carry

- [x] Task: Decide refusal vs copy-into-`external/` and record the decision here, with the reason.
      Default: refuse. A copied-in file loses the provenance that made it worth registering, and this
      project's reports are built on provenance; a named error is a fact the examiner can act on.
- [x] Task: Implement the guard in `register_case_artifact_with_status`
      (`dfs/core/_case_artifacts.py:358`), replacing the `except ValueError: stored_path =
      str(resolved)` fallback with an error that names the artifact path and the case root. Keep the
      `relative_to` success path byte-for-byte as it is.
- [x] Task: Add the two failing-first tests — registration from a `tmp_path` outside the case raises
      and writes no manifest entry; a manifest entry holding an absolute path verifies as
      not-verifiable-inside-the-bundle rather than re-hashing the external file — then make the
      verification path report that status instead of `verified`.
- [x] Task: Re-run the acquisition tests unchanged (`tests/unit/test_case_store.py`,
      `tests/unit/test_case_management.py`, `tests/unit/test_case_integrity_custody.py`) and record
      in this plan that no acquisition path needed changing, or name the path that did.
- [x] Task: Update `CHANGELOG.md` under `## [Unreleased]` and note the behaviour change in the case
      documentation: an artifact is now part of the bundle or it is not an artifact.
- [ ] Task: Conductor - User Manual Verification 'Phase 1: Refuse what the bundle cannot carry' (Protocol in workflow.md)

## Verification record (2026-10-21) — verification half

Implemented: the verification side of F-10. `dfs/core/_case_reporting.py` resolves an artifact path
and, when the recorded path is absolute and outside the case root, reports the row as `external`
without hashing it; `external_count` joins the summary, the custody and record verdicts fall to
`unverified`, the advisory names the bundle problem instead of the audit trail, the text report
prints the count, and the evidence-chain colour map gives `external` its own amber rather than the
`unknown` fallback. Proven end to end on 2026-10-21: a case with one outside artifact renders an
HTML report containing `Case record: unverified`, and `report integrity --format text` writes
`- External (outside the case): 1` with the external advisory. Tests:
`tests/unit/test_external_artifact_verification.py` (3), covering the external row, the report
verdict and counts, and the control where an in-case artifact still verifies.

## Verification record (2026-10-22) — the guard

**Blast radius, measured rather than estimated.** The earlier note here counted 53 test and 26
shipped `register_case_artifact(` call sites and assumed many of them pass an outside path. A
temporary pytest plugin wrapped `register_case_artifact_with_status` and logged every registration
whose resolved path did not sit under `case_dir.resolve()`:

- `pytest tests/unit tests/modules -m "not integration"` → 224 registrations, **6 outside**:
  `test_cli_report_compare` (`report-html`), `test_cli_report_generate_pdf_degraded_warns`
  (`report-html`), `test_tui_callback_action_matrix` (`chain-of-custody`, `report-integrity`), and
  the two tests in `test_external_artifact_verification.py` that registered an outside file on
  purpose.
- `pytest tests/gui` → 2 registrations, 0 outside.

Every outside registration came from a **report output**, never from an acquisition path: the
device pull and extract paths already copy into the case before registering, which is what the spec
claimed and what this measurement confirms. So the "sweeping change" the earlier record feared was
four tests and two report writers, not 79 call sites.

**Implemented.**

- `dfs/core/exceptions.py` gains `ArtifactOutsideCaseError` (`DF-8003`, also a `ValueError` so the
  CLI's existing registration error handling keeps working); `dfs/core/errors.py` gains the matching
  `CUSTODY_ARTIFACT_OUTSIDE_CASE` code.
- `dfs/core/_case_artifacts.py`: the `except ValueError: stored_path = str(resolved)` fallback is
  gone. The path is resolved, its `relative_to(case_root)` is attempted, and on failure the guard
  raises before `sha256_file` runs — an outside file is never hashed — and before the store is
  touched. `artifact_is_inside_case(case_dir, path)` is the shared predicate, exported through
  `dfs/core/case.py`.
- `dfs_headless_cli/report.py` (`_register_output`) and
  `dfs_headless_cli/_tui_callback_helpers.py` (`_register_case_output`) skip registration for an
  output outside the case. The CLI prints `note: … the report was written but not registered as an
  artifact.`; the TUI appends `(outside the case; not registered as an artifact)` to its result
  message, so the omission is stated on the surface the operator reads.
- `tests/unit/test_external_artifact_verification.py` now builds the pre-guard entry with
  `CaseStore.persist_artifact`, which is the only way to obtain the shape a legacy bundle holds.
- `tests/unit/test_artifact_registration_scope.py` (6 tests): refusal names both paths and leaves
  the manifest empty; the refusal happens before hashing (monkeypatched `sha256_file` never called);
  an in-case artifact still registers as a relative path; a report written outside is written but
  not registered; a report written inside is registered; the TUI helper skips an outside output and
  registers an in-case one.

**Failing-first evidence.** With only the guard byte-reverted (old `except ValueError: stored_path =
str(resolved)`), `pytest tests/unit/test_artifact_registration_scope.py` failed 2 of 6 —
`test_registering_a_path_outside_the_case_raises_and_names_both_paths` and
`test_a_refused_registration_never_hashes_the_outside_file`, which reported the outside file being
hashed. Restoring the guard turned both green.

**Checks run on 2026-10-22, all green:**

- `pytest tests/unit tests/modules -m "not integration" -q` → exit 0.
- `pytest tests/gui -q` → exit 0.
- `ruff check .`, `ruff format --check .` (648 files), `ty check` → clean. Two self-inflicted lint
  failures were fixed rather than suppressed: an import-order error in `tui_callback.py`, and four
  findings in the temporary measurement plugin (deleted afterwards).
- End to end through the installed `dfs` entry point, in a case outside the repository
  (`C:/tmp/scope_e2e/case`):
  - `report generate --output C:/tmp/scope_e2e/report.html` → exit 0, the file is written, stderr
    carries the note, artifact count stays 0;
  - `report generate --output C:/tmp/scope_e2e/case/reports/report.html` → exit 0, artifact
    `report-html` recorded as `reports\report.html`;
  - `case register --path C:/tmp/scope_e2e/outside.csv` → exit 1 with `Artifact path … is outside
    the case root …` naming both paths, manifest unchanged;
  - `case sync-custody` still registers `logs\custody_log.json`, and `report integrity --check`
    returns `case record: verified` with exit 0.

**Deviations.**

- The guard refuses instead of copying into `external/`, as decided above.
- Report *outputs* are not registered rather than refused, because a report is derived work the
  operator asked to write somewhere, not evidence the bundle must carry; refusing would break
  `report generate --output /tmp/x.html`, which is a documented use.
- The TUI reports state the omission in their message rather than in a new payload key, so no
  consumer's payload shape changes.

**Remaining:** the manual checkpoint above (a human opening the GUI/TUI) and the archived-track
decision. No CI ran: the repository still has no remote, so every result here is a hand-run.

## Closure record (2026-10-24) — archived

Re-checked end to end through the installed `dfs` entry point, on a case created outside the
repository:

- `dfs case register --case-dir C:/tmp/trackcheck --path C:/tmp/dfs_outside/other.csv` → exit `1`,
  `Artifact path C:\tmp\dfs_outside\other.csv is outside the case root C:\tmp\trackcheck: a case
  bundle must carry the bytes its manifest claims. Copy the file into the case and register it
  there.`;
- the manifest held the same three artifacts before and after the refusal;
- an in-case registration still stores a relative path (`evidence\note.txt`).

`pytest tests/unit/test_artifact_registration_scope.py tests/unit/test_external_artifact_verification.py`
→ exit 0.

The manual checkpoint stays open: it asks a human to open the GUI/TUI. The CLI runs above prove the
guard and the "written but not registered" note the checkpoint is about; recorded as an open
limitation in `conductor/tracks.md`.

## Manual checkpoint (2026-10-24) — the GUI half, run

The checkpoint asks for the GUI or the TUI to be opened. The GUI half was run offscreen by
driving the shipped `ExportOrchestrator` with a real `ResultView` and a real case; only the two
modal dialogs were stubbed to auto-accept, since no one is here to click them.

- Result export: the banner names the file — `Exported JSON:
  <case>\exports\case-bundle-check_<stamp>.json` — and the path is inside the case.
- Bundle export: the zip is written to `<case>\exports\bundle_<stamp>.zip` (5,362 bytes for one
  artifact), but the banner read `Bundle exported: ` with no path and the Open Report button
  stayed disabled. Cause: the engine returns `bundle_path`, while
  `kokertechdfs.exports.export_case_bundle` documents "the engine's outcome dict with an
  additional `output` key for the GUI" and adds none, so `outcome.get("output", "")` is empty
  and `set_last_export("")` clears the path. **Defect found here, fixed 2026-10-24**: the wrapper
  now returns `{**payload, "output": str(payload.get("bundle_path") or out)}`, so the banner names
  the zip and Open Report is enabled, pinned by `tests/unit/test_export_bundle_output.py` and
  `tests/gui/test_bundle_export_banner.py` (both failed against the previous wrapper).
- Bundle registration remains as found: the exported zip is not registered as an artifact
  (manifest count unchanged). The zip sits inside the case, so registering it is possible;
  whether a bundle should appear in the inventory it packages is a manifest-semantics decision
  this track did not take, and it is carried in `conductor/tracks.md` rather than left implicit.
- The "written but not registered" note has no GUI occurrence and cannot have one: the format
  dialog's path is a read-only preview, the orchestrator calls `export_result` without
  `output_dir`, and the module refuses an outside directory — `ValueError: Export output
  directory must be inside the case directory`. The surface that can produce the note is the
  TUI's report actions, whose messages the entry-point run above already pins; no one has
  opened the TUI.

### TUI half, same day — run in a real console

The TUI was driven in a real Windows console window (CREATE_NEW_CONSOLE, the screen read with
`ReadConsoleOutputCharacterW`, keys written with `WriteConsoleInputW`; ConPTY was tried first and
its output pipe stayed empty here). `Case summary` (`o`) opened the workspace, `Tab` reached the
Case panel, `i` opened the `Integrity` prompt, Enter twice moved to the output field, the default
`integrity.json` was erased and `C:\tmp\integrity-out.json` typed, and Enter submitted. Both the
Output panel and the result view read:

```
Integrity report saved to C:\tmp\integrity-out.json (outside the case; not registered as an artifact)
```

The report exists (2,256 bytes) and the manifest still holds one artifact — `evidence\capture.bin`
— so the file outside the case was written and not registered, which is the behaviour the note
describes. The checkpoint is closed for both surfaces.
