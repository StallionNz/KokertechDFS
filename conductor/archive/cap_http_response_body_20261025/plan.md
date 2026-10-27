# Implementation Plan: Cap the response body the threat-intel client reads

**Track:** cap_http_response_body_20261025
**Source finding:** SEC-4 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write the failing test named in the finding's `Verify` line and confirm it
      fails for the stated reason: a reader that implements `read(amt)` but not
      `read1` fell through to an argument-less `read()`, so a one-byte-forever
      body raised `TypeError` — reported as the generic `HTTP GET failed`, naming
      no ceiling — instead of stopping at the cap.

## Phase 2: Fix

- [x] Read in bounded chunks against a named ceiling (`_MAX_RESPONSE_BYTES`,
      32 MiB) and raise `HttpError` naming the cap when it is exceeded.
- [x] Keep the bounded read for a reader with no `read1`: ask for
      `_RESPONSE_READ_CHUNK` bytes at a time, and fall back to one whole-body read
      only for a reader that accepts no amount at all.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and
      `ty check`.

## Risks

- A legitimate large TAXII bundle must still parse: pick the ceiling from a real
  payload size and say so in the constant's comment.

## Phase log (2026-10-27)

`_read_capped` prefers `read1`, then asks `read(_RESPONSE_READ_CHUNK)` — the
`http.client` bounded read — so a server that drip-feeds one byte at a time is
stopped at the ceiling however it is read. Only a reader that takes no amount at
all is read whole, and that result is bounded after the fact. Pinned by
`tests/unit/test_core_http.py`:
`test_http_response_body_cap_stops_a_read_amount_double` and
`test_http_response_body_cap_returns_a_body_under_the_ceiling`, alongside the
existing `test_http_response_body_over_the_ceiling_is_refused` for the `read1`
path.

The 32 MiB ceiling is a judgement: well above any threat-intel JSON this engine
consumes, far below what would exhaust a workstation. No real bundle was
measured to set it, so the constant's comment does not claim one.
