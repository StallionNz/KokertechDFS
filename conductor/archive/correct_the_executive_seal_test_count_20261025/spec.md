# Feature Specification: Correct the executive-seal test count in the changelog

## Overview

`CHANGELOG.md:48` says `Pinned by six tests in`. `tests/unit/test_record_verdict_surfaces.py`
holds five executive-seal tests: `test_the_executive_seal_names_the_custody_chain`,
`test_a_modified_artifact_is_an_invalid_chain_not_a_case_verdict`,
`test_a_missing_artifact_is_an_unverified_chain`,
`test_an_empty_inventory_claims_no_custody_verification` and
`test_a_report_without_an_integrity_block_claims_no_custody_verdict`. A count is the
one form of evidence a reader can check in a sentence, so being wrong there costs the
rest of the entry its credibility.

## Goals

- The release note's coverage claim matches the tests that exist.
- The claim resolves to test names, so a future reader does not have to count.

## Scope

**In:** the executive-seal bullet in `CHANGELOG.md`.
**Out:** the tests themselves, which are correct.

## Acceptance criteria

- [ ] The bullet says five, or names the five tests.
- [ ] `pytest tests/unit/test_record_verdict_surfaces.py -k executive --collect-only` prints five tests.
