# Feature Specification: Fetch one job with one query

## Overview

`CaseStore.get_job` returns `next((job for job in self.load_manifest().jobs if job.job_id == job_id), None)` at `dfs/core/_case_store.py:663`, so reading one job row reconstructs every artifact, job and runtime session in the case. `dfs/core/_case_jobs.py` calls it at the start of each job update (lines 292, 340 and 393), so a 40-step workflow on a 2,000-artifact case pays 40 full manifest reconstructions — three `SELECT *` scans each — to update one row per step. The cost is unmeasured — this audit took no timings.

## Goals

- One indexed query returns one job, with the same fields and defaults `load_manifest` produces.
- Job updates produce an identical manifest.

## Scope

**In:** `dfs/core/_case_store.py` (`get_job`) and the job writers in `dfs/core/_case_jobs.py`.
**Out:** the jobs table schema and the job step model.

## Acceptance criteria

- [ ] The measurement named in the finding's `Verify` line is taken before and after, with both numbers recorded: `get_job` on a 5,000-artifact store returns from an indexed query rather than a full load.
- [ ] The same test fixtures produce identical job objects, including steps and id counters, before and after.
