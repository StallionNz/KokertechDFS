# Feature Specification: A TCP serial must still name the triage summary

## Overview

`TriageWizardDialog._write_summary` built `triage_summary_{self._serial}.json`.
An ADB-over-TCP serial is `host:port`, and `:` is illegal in a Windows filename,
so `write_text` raised, the `OSError` branch logged a warning, and the run ended
with no summary and no registered artifact while the UI said the triage
completed. Triage over TCP is the normal path for a forensically acquired
device.

Found as `ENHANCE-8` in `conductor/audits/ADVISORY_Dfs_20261031.md`.

## Goals

- Reduce the serial to one filename component.
- Surface a failed summary save as an error state, not a log line.

## Scope

**In:** `_write_summary` in `kokertechdfs/ui/triage_wizard.py`, and
`safe_record_name` moved to `dfs/core/path_safety.py` so the GUI does not import
an exploit-scope module for it. `dfs_headless_cli/exploit/_scope_case.py`
re-exports the name its callers import.

**Out:** the summary's contents, the export button (ENHANCE-12), and the
registration call.

## Acceptance criteria

- [x] `_write_summary` with serial `192.168.1.5:5555` writes one file whose name
      contains no `:` and registers it as a `triage-summary` artifact.
- [x] A write failure sets the status label to an error naming the reason.
