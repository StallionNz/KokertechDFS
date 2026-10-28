# Implementation Plan: Report a TAXII parse failure instead of mining the broken body as text

**Track:** parse_failure_must_not_fall_back_to_text_mining_20261025
**Source finding:** REPO-8 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Add the failing test from the `Verify` line: a non-JSON body currently returns mined indicators instead of a failure. — `test_ioc_stix_and_taxii_reject_unparseable_bodies` in `tests/unit/test_intelligence_cve_ioc_vt.py` feeds an HTML body to both loaders.

## Phase 2: Fix

- [x] Catch the parse error, record it as an acquisition failure for the feed, and return no indicators; keep the text fallback for text sources only. — `load_stix_indicators_from_url` and `load_taxii_indicators` (`dfs/modules/intelligence/ioc.py`) call `_record_parse_failure`, which appends the reason to the caller's `errors` list and logs `ioc_feed_parse_failed`, then return no matches. `_load_feed_records` raises `IntelligenceError(errors[0])`, so the feed's own sync row reads `error` instead of `updated` with zero indicators. `detect_iocs` is still what a `raw_url` feed uses, because a text body is text.

## Phase 3: Verify

- [x] Re-run the new test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- Some TAXII servers return a plain-text document by design; the fallback must remain reachable when the content type says text, not when a JSON parse merely failed. — No content type is sniffed: the loader's job is STIX, so a body it cannot parse is a failed read of that feed. A source that is text by nature is configured as a `raw_url` feed, which is the path the `raw_url` test pins.

## Phase log (2026-10-28)

Landed in `db9ef37` ("land the first wave of the 2026-10-25 audit tracks") and never ticked, so the track read as open while the tree already behaved.

Verified on 2026-10-28: `test_ioc_stix_and_taxii_reject_unparseable_bodies` asserts both loaders return no indicators and record the reason, and `test_ioc_db_sync_supports_raw_url` still mines `192.0.2.4` and a URL out of a text body. `tests/unit/test_ioc_db.py`, `test_intelligence_cve_ioc_vt.py` and `test_ioc_stix.py` — 34 passed, exit 0.
