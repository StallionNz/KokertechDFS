# Feature Specification: Write the manifest without reloading it first

## Overview

`write_manifest_snapshot` reloads the case at `dfs/core/_case_store.py:520` (`if manifest is None: manifest = self.load_manifest()`), and both `persist_job` at line 659 and the runtime-session writer at line 747 call it with no manifest, so every job or session write reconstructs all artifacts, jobs and sessions and then rewrites `case_manifest.json`. Artifact registration does pass a snapshot (line 590) but first loads the whole manifest for its conflict check (`dfs/core/_case_artifacts.py:360`), and `dfs_headless_cli/_extract_all.py:419` registers each output in a loop. On a 2,000-artifact case with 11 outputs per run, bookkeeping costs files × case size and the last file of a large pull is the slowest. The cost is unmeasured — this audit took no timings.

## Goals

- One manifest load serves a job write, a session write, and a batch of registrations.
- The manifest on disk is identical after the change, including ordering and timestamps.

## Scope

**In:** `dfs/core/_case_store.py` (`write_manifest_snapshot`, `persist_job`, the session writer), the registration conflict check, and a batch entry point used by `extract all`.
**Out:** the SQLite schema and the manifest JSON format.

## Acceptance criteria

- [ ] The measurement named in the finding's `Verify` line is taken before and after, with both numbers recorded: 200 sequential registrations into a 2,000-artifact case write the manifest once after the change, 200 times today.
- [ ] The same test fixtures produce an identical manifest after the change.
