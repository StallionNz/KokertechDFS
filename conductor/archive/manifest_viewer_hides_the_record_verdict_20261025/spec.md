# Feature Specification: Show the case-record verdict in the manifest viewer's integrity tab

## Overview

`kokertechdfs/ui/manifest_viewer.py:493` builds its summary rows from the artifact counts plus `self._integrity.get("custody_chain", {}).get("verification", {}).get("status", "unknown")`. Neither `summary["custody_chain_status"]` nor `summary["case_record_status"]` is read anywhere in the dialog. On a case whose store lost an event row while the bytes are intact, the tab shows zero modified or missing and "Custody Chain verified", saying nothing about the broken record.

## Goals

- The dialog shows the same two verdicts the reports show, under the same vocabulary, and labels the entry-hash verdict for what it is.

## Scope

**In:** `kokertechdfs/ui/manifest_viewer.py` and `tests/gui/test_manifest_viewer_integrity.py`.
**Out:** the report templates and `case_integrity_report` itself.

## Acceptance criteria

- [ ] `tests/gui/test_manifest_viewer_integrity.py` renders custody `verified` beside `case_record_status: invalid` and asserts a "Case record" row reading `invalid`.
- [ ] The entry-hash verdict is labelled so it cannot be mistaken for the custody verdict.
- [ ] An integrity state of `unavailable` still shows the reason instead of zeroed counts.
