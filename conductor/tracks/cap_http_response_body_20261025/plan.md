# Implementation Plan: Cap the response body the threat-intel client reads

**Track:** cap_http_response_body_20261025
**Source finding:** SEC-4 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Write the failing test named in the finding's `Verify` line and confirm it fails for the stated reason: the call consumes an unbounded fake body.

## Phase 2: Fix

- [ ] Read in bounded chunks against a named ceiling (`_MAX_RESPONSE_BYTES`, e.g. 32 MiB for intel JSON) and raise `HttpError` naming the cap when it is exceeded.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- A legitimate large TAXII bundle must still parse: pick the ceiling from a real payload size and say so in the constant's comment.
