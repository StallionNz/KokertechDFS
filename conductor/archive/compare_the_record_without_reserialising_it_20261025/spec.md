# Feature Specification: Compare the record without re-serialising the whole manifest

## Overview

At `dfs/core/_case_reporting.py:233` the record check builds `expected = json.loads(json.dumps(dataclasses.asdict(manifest), default=str))` — a full dict copy of every artifact, job and session, dumped to JSON text and parsed back — and then reads and parses `case_manifest.json` for comparison. On a 5,000-artifact manifest that is roughly 5 MB of JSON, three full serialisations plus a file parse, paid by every integrity report: `report generate`, `report integrity --check`, a bundle export and the GUI manifest viewer. The answer is usually `in_sync: true`. The cost is unmeasured — this audit took no timings.

## Goals

- The comparison reads the file once and normalises the store-side manifest once, with no dumps/loads round trip, or compares a persisted digest.
- `in_sync`, its reason and the verdict are unchanged for every case.

## Scope

**In:** `dfs/core/_case_reporting.py` (the record comparison) and any persisted digest it needs.
**Out:** the manifest JSON format and the verdict vocabulary.

## Acceptance criteria

- [ ] The measurement named in the finding's `Verify` line is taken before and after, with both numbers recorded: the path no longer calls `json.dumps` on the manifest, and the 5,000-artifact timing is recorded.
- [ ] The same fixtures, including a deliberately drifted manifest, produce the same `in_sync` result and reason.
