# Implementation Plan: Produce a checksummed release artifact from a tag

**Track:** a_release_must_ship_a_verifiable_artifact_20261025
**Source finding:** REL-4 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Confirm no `on: push: tags:` trigger and no `upload-release-asset`/`gh release` step exists in the workflow.

## Phase 2: Change

- [ ] Add a tag-triggered job that reuses the existing gates, builds wheel, sdist and bundle, writes `SHA256SUMS`, and uploads them as release assets.

## Phase 3: Verify

- [ ] Tag a rehearsal version and confirm the release carries the four assets and that each checksum matches a fresh download.
- [ ] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; the workflow itself must parse.

## Risks

- The job must not publish a release from a tag whose commit the normal gate never passed; make it depend on the gate job rather than duplicating the steps.
