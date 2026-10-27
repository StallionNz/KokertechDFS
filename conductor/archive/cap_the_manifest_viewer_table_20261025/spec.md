# Feature Specification: Cap the manifest viewer's artifact table

## Overview

`_build_artifacts_tab` creates seven `QTableWidgetItem` objects per artifact inside a loop over every registered artifact at `kokertechdfs/ui/manifest_viewer.py:346-353`, with no row cap; the dialog has a filter box but materialises every row before the user can type in it. On a case with 5,000 artifacts that is 35,000 Qt items constructed on the GUI thread before the tab renders: a multi-second freeze and tens of MB of widget state for rows nobody has asked for. The cost is unmeasured — this audit took no timings.

## Goals

- The table renders a bounded first page with a visible `showing 500 of N` note.
- The filter searches every artifact, not only the rendered page.

## Scope

**In:** `kokertechdfs/ui/manifest_viewer.py` (the artifact tab builder and its filter) and a test under `tests/gui/`.
**Out:** the artifact detail panel and the integrity tab.

## Acceptance criteria

- [ ] The measurement named in the finding's `Verify` line is taken before and after, with both numbers recorded: a 5,000-artifact manifest fills at most 500 rows.
- [ ] The same test fixtures show the same artifacts, in the same order, and the filter finds a row that only exists past the cap.
