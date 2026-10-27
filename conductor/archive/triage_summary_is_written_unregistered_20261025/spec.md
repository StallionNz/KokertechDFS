# Feature Specification: Register the triage summary it writes into the case

## Overview

`kokertechdfs/ui/triage_wizard.py:360` builds `out_file = Path(self._case_dir) / f"triage_summary_{self._serial}.json"`, writes it with `out_file.write_text(...)` and logs "Auto-saved triage report to case". Nothing calls `register_case_artifact`, so the file never enters `case_manifest.json`, the integrity report or an exported bundle. The dialog's success message is the only evidence it exists.

## Goals

- A summary written into a case is a registered artifact, and a registration failure is reported rather than logged as success.

## Scope

**In:** `kokertechdfs/ui/triage_wizard.py` and the triage cases in `tests/gui/test_gui_enhancements.py`.
**Out:** the engine's `register_case_artifact` contract and the summary payload.

## Acceptance criteria

- [ ] A GUI test runs triage against an active case and asserts the summary appears in the case manifest's artifacts.
- [ ] Registration failure surfaces as an error in the dialog, not as a success log line.
- [ ] The artifact carries category `triage-summary` and source command `gui.triage`.
