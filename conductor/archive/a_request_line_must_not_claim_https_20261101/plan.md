# Implementation Plan: A request line must not claim https

**Track:** a_request_line_must_not_claim_https_20261101
**Source finding:** ENHANCE-9 in conductor/audits/ADVISORY_Dfs_20261031.md

## Phase 1: Red tests

- [x] Task: Add four tests to `tests/unit/test_network_api_discovery.py` (bare line, absolute URL, note fires, note silent for https). Observed failing: `url` began `https://`, `scheme` absent, and the note never fired.

## Phase 2: Record the scheme honestly

- [x] Task: `_request_url` joins host and path without a scheme; request records carry `scheme` and `scheme_inferred`, and full-URL records derive the scheme they carry.
- [x] Task: `_review_notes` reads `scheme_inferred` as well as an explicit `http://`.

## Phase 3: Verify

- [x] Task: `tests/unit/test_network_api_discovery.py`, `test_network_parser.py`, `test_network_parser_phase4.py`, `test_network_parser_status.py` exit 0.
