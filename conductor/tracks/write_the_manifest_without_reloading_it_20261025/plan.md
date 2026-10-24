# Implementation Plan: Write the manifest without reloading it first

**Track:** write_the_manifest_without_reloading_it_20261025
**Source finding:** PERF-6 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md
**Cost:** unmeasured — measure first.

## Phase 1: Measure

- [ ] Time 200 sequential `register_case_artifact` calls into a 2,000-artifact case and count `write_json` calls (200 today).

## Phase 2: Change

- [ ] Load the manifest once and pass it to `write_manifest_snapshot` from `persist_job` and the session writer, and give the registration loop a batch entry point that registers N files and writes one snapshot.

## Phase 3: Verify

- [ ] Re-run the 200-registration measurement; record the after count and time beside the before numbers.
- [ ] Run the case-store, artifact and `extract all` tests, then `ruff check`, `ruff format --check` and `ty check`.

## Risks

- A snapshot held across several writes can drop a row another writer added in between. The batch entry point must be the only writer for its duration, and single writes must keep today's freshness guarantee.
