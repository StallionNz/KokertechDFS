# Implementation Plan: Fix docs layout and author the module reference

Tracks the F-1 fix. Scope note: this track creates `docs/`, moves the manual,
generates the module reference, hardens the packaging specs, and closes the marker
gap. It does **not** change the onboarding failure path — that is the separate
F-9 track (rank 6), deliberately kept out so a real defect cannot hide behind a
directory creation (report §8.1).

## Phase 1: Docs layout and the manual — DONE

- [x] Task: Confirm the two `TestQuickstartManualLink` expectations fail for the missing-file reason
  - Evidence: `tests/gui/test_onboarding.py` failed 2 tests before the move (manual link never rendered; the reset assertion was then a no-op).
- [x] Task: Move `USER_MANUAL.md` to `docs/USER_MANUAL.md` (single copy; no root duplicate) and update the two inbound links in `README.md`
  - Evidence: `ls docs/` → `USER_MANUAL.md`, `MODULES_REFERENCE.md`; no root `USER_MANUAL.md` remains. Only `README.md:20` and `:27` referenced it.
- [x] Task: Confirm `_user_manual_path()` resolves and the onboarding tests pass
  - Evidence: `pytest tests/gui/test_onboarding.py -q` → **19 passed, exit 0**.
- [x] Task: Conductor - User Manual Verification 'Phase 1: Docs layout and the manual' (Protocol in workflow.md)

## Phase 2: Generated module reference — DONE

- [x] Task: Write the drift guard test
  - Evidence: `tests/unit/test_modules_reference.py` (7 tests) — failed before the file existed, passes now.
- [x] Task: Implement `scripts/gen_modules_reference.py`
  - Handles both catalogue styles: `module()/action()` helpers and the raw `ModuleEntry`/`ModuleAction` struct literals in `exploitation.rs`. `--check` exits 1 on drift.
- [x] Task: Generate the committed reference and confirm idempotency
  - Evidence: `15 modules, 118 actions`; `--check` → exit 0 immediately after generation.
- [x] Task: Negative control — prove the guard catches drift
  - Evidence: appended a stale line → `--check` exit 1, and `test_reference_matches_fresh_generation` FAILED. Restored → exit 0.
- [x] Task: Confirm the two `TestModuleReference` expectations pass
  - Evidence: `pytest tests/gui/test_launch.py -q` → exit 0.
- [x] Task: Conductor - User Manual Verification 'Phase 2: Generated module reference' (Protocol in workflow.md)

## Phase 3: Packaging guard, marker honesty, suite verification — DONE

- [x] Task: Make both PyInstaller specs raise a clear error when `docs/` is missing
  - Evidence: guard exercised with 4 scenarios per spec — `docs/` absent → RuntimeError; manual missing → RuntimeError; both present → passes; real `docs/` → passes. Both specs `py_compile` clean. `clean_dist` was **not** executed (it deletes `dist/`).
- [x] Task: Add the `gui` marker to every unmarked module in `tests/gui/`
  - Evidence: 24 modules got module-level `pytestmark`; `test_manifest_viewer.py` (one class missing its decorator) and `test_case_browser.py` also got module-level markers.
  - Correction to the scan report: the gap was **much wider** than "two classes". Baseline measured `292` GUI tests / `25` files still selected under `-m "not gui"`. Now **0** GUI nodes are selected.
- [x] Task: Run the whole suite and confirm no failure is caused by a missing `docs/`
  - Evidence: **1585 tests, 1577 passed, 0 failures, 0 errors, 8 skipped.** Measured with `--junitxml` because this shell truncates pytest's stdout: part 1 = `tests --ignore=tests/gui` (exit 0), part 2 = each `tests/gui/*.py` in its own process (27/28 exit 0; see the teardown crash note below).
- [x] Task: Record the change under `## [Unreleased]` in `CHANGELOG.md`
  - Evidence: `CHANGELOG.md` created with the T1 entries.
- [x] Task: Conductor - User Manual Verification 'Phase 3: Packaging guard and marker honesty' (Protocol in workflow.md)
  - Verified against the live tree on 2026-10-16 after the full gate run: `_user_manual_path()`/`_module_reference_path()` both resolve to existing files under `docs/`, no root `USER_MANUAL.md`, the two formerly-red GUI files exit 0 (52 passed), `-m "not gui"` selects 0 of 172 files from `tests/gui/`, `gen_modules_reference.py --check` exit 0 (15 modules / 118 actions), packaging-spec guard tests 12 passed, whole-tree `pytest` exit 0 (1644 cases, 0 failed, 8 skipped, 3 runs). The QThread finding above was corrected during that run.

## Findings raised while implementing this track (outside F-1's scope)

Both were found by running things rather than reading them, and both were
pre-existing — neither is caused by this track's changes.

1. **`tests/gui/test_adb_setup_dialog.py` aborts the interpreter at exit.** All 16
   of its tests pass, then the process dies with `QThread: Destroyed while thread
   '' is still running` and exit 127, before pytest prints a summary. That file
   already carried its `gui` marker and was not modified by this track. The leaked
   thread is a real defect and needs its own track.
   - **Corrected during verification (2026-10-16):** the abort is
     shutdown-order-dependent, not a blanket failure of a single-process run, and
     the sentence that used to stand here ("a single-process full-suite run dies
     after ~17 GUI tests") does not reproduce. Measured: `pytest
     tests/gui/test_adb_setup_dialog.py` → exit 127 in 3/3 runs with all 16 tests
     passing; `pytest tests/gui` → exit 127 after 19 tests, no summary; **whole-tree
     `pytest` (in which this very file is collected *first*) → exit 0 with 1644
     cases, 0 failed, 8 skipped, and it did so in three consecutive runs.** Which
     behaviour you get depends on what is still alive at interpreter shutdown, so
     the one-file-per-process GUI run stays the reliable way to get GUI counts.
2. **`tests/unit/test_property_bruteforce.py::test_dictionary_attack_not_in_wordlist`
   was flaky by construction.** It draws `password` from `[a-z0-9]{1,8}` and then
   writes a fixture wordlist containing `other`, `password` and `123456`, so the
   draw can coincide with an entry and the "not in wordlist" assertion fails. It
   failed in the full-suite run and passed in isolation under five seeds. Fixed
   with `assume(password not in _WORDLIST_WORDS)`, which makes the intended
   precondition explicit; the property is still exercised for genuine
   non-members. Verified: the three poisoned values are now rejected by
   `assume()`, `'zzzz'` still runs and passes.
