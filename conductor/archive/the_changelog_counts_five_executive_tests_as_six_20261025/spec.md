# Feature Specification: Say five executive-seal tests, or name them

## Overview

`CHANGELOG.md:48` says the executive seal's states are "Pinned by six tests in `tests/unit/test_record_verdict_surfaces.py`". The module holds five executive-seal tests: `test_the_executive_seal_names_the_custody_chain`, `test_a_modified_artifact_is_an_invalid_chain_not_a_case_verdict`, `test_a_missing_artifact_is_an_unverified_chain`, `test_an_empty_inventory_claims_no_custody_verification` and `test_a_report_without_an_integrity_block_claims_no_custody_verdict`. A count is the one form of evidence a reader can check in a sentence, so an off-by-one there costs the rest of the entry its credibility, and it hides which of the five states is unpinned if one is.

## Goals

- The release note states the real count, or replaces the count with the test names so the claim resolves to actual tests.

## Scope

**In:** the executive-seal paragraph of the `## [Unreleased]` section in `CHANGELOG.md`.
**Out:** the tests themselves and the other changelog entries.

## Acceptance criteria

- [ ] `./.venv/Scripts/python.exe -m pytest tests/unit/test_record_verdict_surfaces.py -k executive --collect-only -q` returns as many tests as the entry claims.
- [ ] The entry no longer claims more coverage than the module provides.
