# Feature Specification: Hash evidence off the GUI thread in the manifest viewer

## Overview

`ManifestViewer.__init__` calls `self._load_data()` at `kokertechdfs/ui/manifest_viewer.py:88`, and that method runs `case_integrity_report(self._case_dir)` at line 110, which hashes every registered artifact through `sha256_file` (`dfs/core/_case_reporting.py:187`) before the dialog is built. On a case holding a 20 GB dump the window does not appear until the whole SHA-256 read finishes, so the application is unresponsive for minutes. The pattern to copy already exists: the status bar reads its record verdict on a worker for the same reason. The cost is unmeasured — this audit took no timings.

## Goals

- The dialog appears immediately, with the Integrity tab in a `checking…` state.
- The integrity report runs on a worker thread and fills the tab when it completes.
- A failed report keeps the existing `unavailable` state and its reason, never zeros.

## Scope

**In:** `kokertechdfs/ui/manifest_viewer.py` (constructor, `_load_data`, Integrity tab state) and a test under `tests/gui/`.
**Out:** the integrity computation itself, and the status bar's existing record-verdict worker.

## Acceptance criteria

- [ ] The measurement named in the finding's `Verify` line is taken before and after, with both numbers recorded: construction returns in under 100 ms for a case with a 2 GB artifact, and the integrity state leaves `checking` when the worker finishes.
- [ ] The same test fixtures produce identical integrity counts and verdicts after the change.
