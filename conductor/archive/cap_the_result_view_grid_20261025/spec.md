# Feature Specification: Cap the result grid before it builds a widget per cell

## Overview

`set_result` calls `self._populate_table_grid(records)` at `kokertechdfs/ui/result_view.py:450` with every record the action returned, and line 499 `item = QTableWidgetItem(cell_text)` runs per cell inside `for row_idx, record in enumerate(records)`; the same path also expands the full payload into the tree model and a hex dump. A browser-history or SMS extraction returning 50,000 rows with 8 columns therefore builds up to 400,000 Qt items on the UI thread after the action finishes, freezing the window for seconds to minutes at the moment the examiner expects results. The cost is unmeasured — this audit took no timings.

## Goals

- The grid renders a bounded first page with a visible `showing N of M — export for all rows` note.
- The export path keeps the full result payload, so no row is lost.

## Scope

**In:** `kokertechdfs/ui/result_view.py` (`set_result`, `_populate_table_grid`, the filter) and a test under `tests/gui/`.
**Out:** the extraction result shape and the export writers.

## Acceptance criteria

- [ ] The measurement named in the finding's `Verify` line is taken before and after, with both numbers recorded: `set_result` with 50,000 synthetic rows holds at most N rows and returns within the fixed budget.
- [ ] The same test fixtures produce identical exported data before and after the change.
