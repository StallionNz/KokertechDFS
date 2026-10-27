# Implementation Plan: Stop asserting a root requirement when the provider query merely found nothing

**Track:** unrooted_fallback_must_not_report_root_required_for_an_empty_provider_20261025
**Source finding:** REPO-2 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Add the failing test from the `Verify` line: a provider stub that returns
      no rows must not raise, and the current code raises `DeviceError`. —
      `test_extract_sms_returns_empty_when_the_provider_answered_with_no_rows`
      (and the call-log and contacts twins) in `tests/unit/test_provider_fallback.py`.

## Phase 2: Fix

- [x] Give `provider_query` an outcome (rows plus a `failed` flag, or a raised
      read error) and keep "no rows" as a successful empty result.
- [x] Update the SMS, call-log and contacts callers to raise only on the failed
      outcome, naming the provider they could not read.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`,
      `ruff format --check` and `ty check`.

## Risks

- The direct-database fallback depends on the current raise to trigger a second
  path; check that a failed provider still reaches that fallback while an empty
  one does not.

## Phase log (2026-10-26)

Landed earlier and never ticked. `dfs/modules/extraction/_provider_query.py`
returns a `ProviderQuery(rows, failed, error)` from `provider_query_result`, and
`_rows_or_raise` raises `ProviderReadError` (a `DeviceError`) only when the query
never ran, naming the source: "Unable to read SMS messages from the content
provider: …". The SMS, call-log and contacts extractors all go through it, so an
empty provider answer returns an empty extraction and a refused one raises.

Pinned by `tests/unit/test_provider_fallback.py`:

- `test_provider_query_result_separates_an_empty_answer_from_a_failed_query`
- `test_extract_sms_returns_empty_when_the_provider_answered_with_no_rows`
- `test_extract_call_logs_returns_empty_when_the_provider_answered_with_no_rows`
- `test_extract_contacts_returns_empty_when_the_provider_answered_with_no_rows`
- `test_extract_sms_reports_a_failed_provider_query`

One wording change from the plan: the callers do not name the *provider URI* in
the error, they name the data ("SMS messages", "call log entries", "contacts"),
which is what the operator searches for and what reaches the CLI message.

Phase 3 run 2026-10-26: `pytest tests/unit/test_extraction_sms.py tests/unit/test_extraction_browser.py tests/unit/test_extraction_messaging.py tests/unit/test_provider_fallback.py -q` -> 46 passed, exit 0; `pytest tests/unit tests/gui -q -p no:randomly` -> 1796 collected, 0 failed, 4 skipped, exit 0; `ruff check` and `ruff format --check` clean on the touched files; `ty check` clean on `dfs/`, `dfs_headless_cli/` and `kokertechdfs/` (tests are outside `[tool.ty.src]`).
