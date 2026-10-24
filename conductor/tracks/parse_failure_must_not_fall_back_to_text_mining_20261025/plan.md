# Implementation Plan: Report a TAXII parse failure instead of mining the broken body as text

**Track:** parse_failure_must_not_fall_back_to_text_mining_20261025
**Source finding:** REPO-8 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Add the failing test from the `Verify` line: a non-JSON body currently
      returns mined indicators instead of a failure.

## Phase 2: Fix

- [ ] Catch the parse error, record it as an acquisition failure for the feed,
      and return no indicators; keep the text fallback for text sources only.

## Phase 3: Verify

- [ ] Re-run the test: it passes.
- [ ] Run the covering test file(s), then `ruff check`,
      `ruff format --check` and `ty check`.

## Risks

- Some TAXII servers return a plain-text document by design; the fallback must
  remain reachable when the content type says text, not when a JSON parse
  merely failed.
