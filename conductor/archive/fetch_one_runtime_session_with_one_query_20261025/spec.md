# Feature Specification: Fetch one runtime session with one query

## Overview

`CaseStore.get_runtime_session` at `dfs/core/_case_store.py:752-757` returns `next((session for session in self.load_manifest().runtime_sessions ...))`, so finding one session reconstructs every artifact, job and session in the case. `dfs/core/_case_runtime.py` calls it before each runtime-session mutation (lines 299, 359 and 401), so every metadata write scales with the evidence count rather than with the number of sessions. The cost is unmeasured — this audit took no timings.

## Goals

- One indexed query returns one runtime session, reconstructed exactly as `load_manifest` reconstructs it.
- Session mutations produce an identical manifest.

## Scope

**In:** `dfs/core/_case_store.py` (`get_runtime_session`) and its callers in `dfs/core/_case_runtime.py`.
**Out:** the runtime-session table schema and the session model.

## Acceptance criteria

- [ ] The measurement named in the finding's `Verify` line is taken before and after, with both numbers recorded: `get_runtime_session` on a 5,000-artifact store returns from an indexed query rather than a full load.
- [ ] The same test fixtures produce identical session objects, including their script list, before and after.
