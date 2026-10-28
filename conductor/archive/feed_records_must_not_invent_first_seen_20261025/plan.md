# Implementation Plan: Stop inventing first_seen for indicators taken from a feed snapshot

**Track:** feed_records_must_not_invent_first_seen_20261025
**Source finding:** REPO-7 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Add the failing test from the `Verify` line: a pulse carrying a created timestamp currently yields the import time. — `test_otx_records_use_the_pulse_timestamp` in `tests/unit/test_ioc_db.py`, extended to the two other payload types by `test_stix_records_use_the_indicator_timestamp` and `test_taxii_records_use_the_object_timestamp`.

## Phase 2: Fix

- [x] Read the payload's own timestamp at each of the three building sites and fall back to the import time only when it is absent. — OTX landed first: `_load_otx_records` reads the indicator's `created` and then the pulse's `created`/`modified`. The STIX and TAXII loaders now carry the object's own clock too — `parse_stix_bundle_for_iocs` attaches `created`, else `modified`, as `IocMatch.feed_timestamp` — and `feed_records()` in `dfs/modules/intelligence/ioc_db.py` is the one place that turns a match into a record, so a feed sync and `dfs intel stix|taxii --db` date a row the same way. `raw_url` stays on the import time, because a text body has no clock to read.
- [x] Name the stored field for what it holds, so a reader is not told the value is a first sighting when it is an import date. — `IocRecord.first_seen_source` holds `feed`, `import` or `unknown`, stored in a `first_seen_source` column that `init_db` adds to a database written before it existed (old rows say `unknown`, not a guessed clock). The upsert keeps the provenance of the timestamp it keeps, so a re-import cannot leave an earlier feed sighting labelled `import`.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- Timestamps arrive in several formats across feeds; parsing must not turn an unreadable value into a zero date, which would sort before every real one. — `parse_feed_timestamp` returns `None` for anything it cannot read, and `feed_records` treats `None` as "the payload said nothing", so an unreadable field falls back to the import time and is labelled `import` rather than sorting first with a `1970` date.

## Phase log (2026-10-28)

The OTX half landed in `db9ef37`; the STIX, TAXII and provenance halves landed here.

Pinned by `tests/unit/test_ioc_db.py`: `test_stix_records_use_the_indicator_timestamp`, `test_taxii_records_use_the_object_timestamp`, `test_a_payload_without_a_timestamp_is_marked_as_the_import_time`, `test_a_reimport_keeps_the_source_of_the_earlier_sighting`, `test_an_existing_database_gains_the_source_column`, and the extended `test_otx_records_use_the_pulse_timestamp` and `test_ioc_db_sync_supports_raw_url`. `tests/unit/test_intel_cli_commands.py::test_intel_stix_dates_a_db_row_by_the_bundle` pins the CLI path.

Recorded limitation: a STIX bundle's `valid_from`/`valid_until` are not read — only `created` and `modified` date the indicator. A feed that publishes a sighting window rather than a creation time therefore still falls back one level.
