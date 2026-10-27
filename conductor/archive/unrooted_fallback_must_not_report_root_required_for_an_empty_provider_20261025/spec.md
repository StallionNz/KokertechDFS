# Feature Specification: Stop asserting a root requirement when the provider query merely found nothing

## Overview

`dfs/modules/extraction/sms.py:78-88` returns the rows when there are any and
otherwise raises `DeviceError("Root required to access mmssms.db")`; the same
shape is at `dfs/modules/extraction/call_logs.py:62-73` and
`dfs/modules/extraction/contacts.py:77-86`. The helper those callers sit on,
`dfs/modules/extraction/_provider_query.py:97-104`, documents that it returns an
empty list both when the provider answered with no rows and when the device
rejected the query, so the callers cannot tell the two apart and always report
the strongest claim.

## Goals

- An empty but successful provider read is reported as an empty extraction.
- A refused or unreadable provider is reported as a read failure naming the
  source, and never as a conclusion about root.

## Scope

**In:** `provider_query`'s return contract and the three callers that turn its
empty list into an error.
**Out:** how the extractors fall back to direct database copies, and the root
detection itself.

## Acceptance criteria

- [ ] `pytest tests/unit/test_extraction_sms.py -k 'empty_provider'` passes: a
      fake provider returning no rows yields an empty result, not `DeviceError`.
- [ ] A provider that raises permission-denied yields a read error naming the
      source, distinguishable from the empty result.
- [ ] The wrong outcome is no longer produced: no empty inbox is reported as
      "Root required".
