# Implementation Plan: One integrity verdict for both surfaces

**Track:** one_integrity_verdict_for_both_surfaces_20261101
**Source finding:** ENHANCE-6 in conductor/audits/ADVISORY_Dfs_20261031.md

## Phase 1: Red tests

- [x] Task: Extend `tests/unit/test_record_verdict_surfaces.py` with the TUI verdicts, the equality of the two renderings, and a payload missing keys. Observed failing: `- External (outside the case):` absent, and the two texts differ.

## Phase 2: One renderer

- [x] Task: Add `render_integrity_text` to `dfs/modules/reporting/context.py` with `.get` for every field and a `ValueError` when there is no summary block — an absent summary is a malformed report, not a case with zero artifacts.
- [x] Task: Make `report.py`'s `_render_integrity_text` translate that `ValueError` into `ClickException`; make the TUI's copy delegate. Remove the now-unused `_object_dict`.

## Phase 3: Verify

- [x] Task: `tests/unit/test_record_verdict_surfaces.py`, `test_report_cli.py`, `test_tui_callback_case_flows.py` and `test_reporting_html.py` exit 0.
