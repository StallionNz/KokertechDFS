# Feature Specification: Say the manifest is unreadable instead of rendering an empty case

## Overview

`kokertechdfs/ui/manifest_viewer.py:100` catches `(json.JSONDecodeError, OSError)` and assigns `self._manifest = {}` with no error state. The Artifacts tab then shows "No artifacts in this case." and the Jobs tab "No jobs have been executed in this case.", while the header reads "Unknown" and the Integrity tab reports its own state. A manifest truncated by an interrupted write is thus presented as an empty case.

## Goals

- An unreadable manifest is named as such in the tabs it would have filled, with the reason, and is never rendered as empty success.

## Scope

**In:** `kokertechdfs/ui/manifest_viewer.py` and `tests/gui/test_manifest_viewer.py`.
**Out:** the write side of `case_manifest.json`.

## Acceptance criteria

- [ ] `tests/gui/test_manifest_viewer.py` opens the viewer on invalid JSON and asserts the unreadable notice appears instead of "No artifacts".
- [ ] The reason (parse error or OS error) is shown, not only a generic failure.
- [ ] The Jobs tab distinguishes unreadable from "no jobs".
