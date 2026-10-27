# Feature Specification: Report a missing column instead of silently selecting NULL for it

## Overview

`dfs/modules/extraction/sms.py:32-34` tries the full projection, then one with
`NULL as type`, then one with `NULL as date, NULL as type`; the first query that
executes wins and every column it could not select becomes NULL. The same ladder
is at `dfs/modules/extraction/_browser_parse_chrome.py:56-58`,
`dfs/modules/extraction/_browser_parse_firefox.py:24-26`,
`dfs/modules/extraction/messaging.py:147-155` and
`dfs/modules/extraction/contacts.py:51`. A database whose timestamp column is
named differently therefore yields a whole batch with no dates, and the third
step also drops the `ORDER BY date DESC` from the successful projection.

## Goals

- A projection the database cannot satisfy is reported as a missing column, not
  as rows whose values are NULL.
- The rows that are returned say which columns were actually read.

## Scope

**In:** the query ladders in the five parsers named above and the result shape
they hand to the extractors.
**Out:** the extraction result envelope and report rendering, except where a
missing column has to reach them.

## Acceptance criteria

- [ ] `pytest tests/unit/test_extraction_sms.py -k 'missing_date'` passes: an
      `sms` table without a date column reports the missing column.
- [ ] No fallback step silently changes the sort order of the rows it returns.
- [ ] The wrong outcome is no longer produced: a batch is never presented as
      undated data when the date column was unreadable.
