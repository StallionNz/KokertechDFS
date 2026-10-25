# Implementation Plan: Produce a checksummed release artifact from a tag

**Track:** a_release_must_ship_a_verifiable_artifact_20261025
**Source finding:** REL-4 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Confirm no `on: push: tags:` trigger and no `upload-release-asset`/`gh release` step exists in the workflow.

## Phase 2: Change

- [x] Add a tag-triggered job that reuses the existing gates, builds wheel, sdist and bundle, writes `SHA256SUMS`, and uploads them as release assets.

## Phase 3: Verify

- [ ] Tag a rehearsal version and confirm the release carries the four assets and that each checksum matches a fresh download.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; the workflow itself must parse. — the workflow parses with `yaml.safe_load`; `tests/unit/test_packaging_specs.py` and `tests/unit/test_footprint_policy.py` pass; ruff, format and `ty` clean; `scripts/check_doc_paths.py` ok against `docs/RELEASING.md`.

## Risks

- The job must not publish a release from a tag whose commit the normal gate never passed; make it depend on the gate job rather than duplicating the steps.

## Phase log (2026-10-25)

**Nothing here has been executed.** No workflow has run (the repository has no
remote), so no tag has been pushed and no release exists.

Phase 1 was done by reading `.github/workflows/ci.yml`: `on:` declared `push`,
`pull_request` and `workflow_dispatch` only, and no step used
`upload-release-asset`, `gh release` or wrote a checksum.

Phase 2 added a `release` job **to `ci.yml` rather than a separate
`release.yml`**, because `needs: [python, rust, windows, packaging, bundle]` is
the provenance this track's Risks section asks for: the job runs only after the
same commit passed every gate, and nothing is duplicated or rebuilt from a
different ref. It is `if: startsWith(github.ref, 'refs/tags/v')`,
`runs-on: windows-latest` (the bundle is a Windows build), and sets
`permissions: contents: write` at job level because the workflow default is
`contents: read`. Steps: checkout of `${{ github.ref }}` (the tag's commit, not
the branch head), the toolchain and `uv sync --locked`, `uv build` (wheel and
sdist), PyInstaller, both specs, the same `--version` assertions as the `bundle`
job, `check_footprint.py --check`, `Compress-Archive` of `dist/kokertechdfs` into
`dist/kokertechdfs-<version>.zip`, a `pwsh` step that writes `dist/SHA256SUMS`
with `Get-FileHash -Algorithm SHA256` in `sha256sum` format (lower-case hex, two
spaces, bare file name, LF endings, no BOM — written as bytes so `sha256sum -c`
on Linux does not reject every line), a verification step that re-reads the list
and recomputes every hash, `actions/upload-artifact` of the four assets, and
`gh release create "${{ github.ref_name }}" --verify-tag` with the four assets
and a `$LASTEXITCODE` check.

`docs/RELEASING.md` is new and documents the four assets, the verification
commands for both platforms, the bundle ceiling and what the gates do **not**
cover (no signing, no branch release, the GUI is started but not driven).

The Phase 3 rehearsal tag and the fresh-download comparison are outstanding.

Updated 2026-10-26: the YAML parses and the scripts the job invokes are covered
by passing tests, so the file is syntactically sound. It has not been executed:
there is no remote to push a tag to, so neither the assets nor `SHA256SUMS`
exist to download.
