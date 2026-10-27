# Implementation Plan: Report a missing column instead of silently selecting NULL for it

**Track:** missing_columns_must_not_be_silent_nulls_20261025
**Source finding:** REPO-4 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Add the failing test from the `Verify` line: a table without the date
      column currently returns rows with `date_ms=None` instead of reporting the
      projection gap. — `test_a_missing_date_column_is_reported_not_presented_as_undated`
      (`-k missing_date`) in `tests/unit/test_extraction_sms.py`.

## Phase 2: Fix

- [x] Make each fallback query report the columns it actually selected (a
      projection field on the result) instead of substituting `NULL`.
- [x] Carry that projection into the extraction result so a missing column is
      visible, and keep the original ordering guarantee in every step.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`,
      `ruff format --check` and `ty check`.

## Risks

- Five parsers share the ladder; a fix in one leaves the others reporting
  undated rows. Apply the same contract to all five, or extract it once.

## Phase log (2026-10-26)

Two thirds of this landed earlier and was never ticked: `SmsMessage` and
`Contact` already carry `missing_columns`, both Sms and contacts parse the
ladder's selected names, and the SMS ladder records `date`/`type` when it
substitutes NULL. What was still missing was the other three parsers' halves of
the same contract, so an unreadable payload or title on a browser or messaging
row was indistinguishable from a stored NULL.

Landed now:

- `dfs/modules/extraction/_browser_models.py` — every browser entry carries
  `missing_columns: tuple[str, ...] = ()`.
- `dfs/modules/extraction/_browser_parse_chrome.py` and
  `_browser_parse_firefox.py` — the ladder's `missing` tuple is attached to each
  download, cookie, login, history and bookmark row instead of only being logged.
- `dfs/modules/extraction/messaging.py` — `TelegramMessage` and `SignalMessage`
  carry `missing_columns`, and both ladders now name the rung's selected columns
  rather than a list of bare strings, so `data`, `out`, `thread_id` and `body` are
  reported when substituted. Every rung keeps its `ORDER BY date DESC`, so no
  fallback changes the row order silently; for SMS, whose last rung loses `date`
  entirely, the reordering is visible because `date` then appears in
  `missing_columns`.

Pinned by:

- `tests/unit/test_extraction_sms.py::test_a_missing_date_column_is_reported_not_presented_as_undated`
- `tests/unit/test_extraction_browser.py::test_a_missing_download_column_is_reported_on_the_row`
- `tests/unit/test_extraction_browser.py::test_a_missing_history_column_is_reported_on_the_firefox_row`
- `tests/unit/test_extraction_browser.py::test_a_complete_schema_reports_no_missing_column`
- `tests/unit/test_extraction_messaging.py::test_a_missing_telegram_column_is_reported_on_the_row`
- `tests/unit/test_extraction_messaging.py::test_a_missing_signal_column_is_reported_on_the_row`
- `tests/unit/test_extraction_messaging.py::test_a_complete_telegram_schema_reports_no_missing_column`

The first three browser/messaging tests fail against the previous code with an
`AttributeError` on `missing_columns` — the field did not exist — and the
complete-schema tests keep the marker honest in the other direction.

Phase 3 run 2026-10-26: `pytest tests/unit/test_extraction_sms.py tests/unit/test_extraction_browser.py tests/unit/test_extraction_messaging.py tests/unit/test_provider_fallback.py -q` -> 46 passed, exit 0; `pytest tests/unit tests/gui -q -p no:randomly` -> 1796 collected, 0 failed, 4 skipped, exit 0; `ruff check` and `ruff format --check` clean on the touched files; `ty check` clean on `dfs/`, `dfs_headless_cli/` and `kokertechdfs/` (tests are outside `[tool.ty.src]`).
