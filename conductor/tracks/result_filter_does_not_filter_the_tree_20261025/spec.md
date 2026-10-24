# Feature Specification: Make the result filter filter what the view actually shows

## Overview

`kokertechdfs/ui/result_view.py:249` promises "Instantly filter rows in table or tree view" in its tooltip, but `_on_filter_changed` loops only `for row in range(self.data_table.rowCount())` and calls `setRowHidden`; the `QStandardItemModel` behind the tree is untouched. `show_result` selects the tree by default, so an operator typing a term that is present sees no change and concludes the result lacks it.

## Goals

- The filter affects the view the user is looking at, and its label says which views it covers.

## Scope

**In:** `kokertechdfs/ui/result_view.py` and `tests/gui/test_result_view_payloads.py`.
**Out:** the tabular record extraction and the hex inspector.

## Acceptance criteria

- [ ] `tests/gui/test_result_view_payloads.py` populates a nested result, types a term into the filter in tree mode, and asserts non-matching tree rows are hidden.
- [ ] Switching to the table view keeps the active filter applied.
- [ ] The tooltip no longer promises a scope the implementation does not cover.
