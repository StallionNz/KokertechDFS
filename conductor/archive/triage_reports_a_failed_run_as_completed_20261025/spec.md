# Feature Specification: Report the triage outcome from the stage results

## Overview

`kokertechdfs/ui/triage_wizard.py:350` sets `self._status_label.setText("✅ Rapid triage completed.")`, fills the progress bar and enables the export button in `_on_all_completed` without reading the `results["stages"][id]["ok"]` values it receives. The same handler runs after the worker breaks out on cancel. An operator whose device was unauthorized, or who stopped the run, is therefore told the acquisition completed and a `triage_summary_<serial>.json` is written into the case.

## Goals

- The completion line states the outcome the stage results support: success only when every selected stage succeeded, otherwise a warning naming the failed and unreached stages.

## Scope

**In:** `kokertechdfs/ui/triage_wizard.py` and a new case in `tests/gui/test_gui_enhancements.py`.
**Out:** the stage implementations, the engine actions they call, and the summary file's schema.

## Acceptance criteria

- [ ] A new case in `tests/gui/test_gui_enhancements.py` drives `_on_all_completed` with an all-failed result and asserts the status text is not `✅ Rapid triage completed.`
- [ ] A partly failed run names the failed stages in the dialog and still allows the export.
- [ ] A run cancelled before its first stage does not announce completion.
