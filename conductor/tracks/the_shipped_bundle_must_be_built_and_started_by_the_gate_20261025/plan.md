# Implementation Plan: Build and start the frozen bundle in CI

**Track:** the_shipped_bundle_must_be_built_and_started_by_the_gate_20261025
**Source finding:** REL-2 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [ ] Add the job with `--version` assertions and confirm it fails on the pre-fix spec (the `ModuleNotFoundError` reproduced by hand on 2026-10-25).

## Phase 2: Change

- [x] Add a Windows packaging job that runs both specs, starts each frozen executable, and uploads the bundle as an artifact.

## Phase 3: Verify

- [ ] Re-run the job on `b63f255`: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and `ty check`; the workflow itself must parse. — `yaml.safe_load('.github/workflows/ci.yml')` parses and lists jobs `python, rust, windows, packaging, bundle, release`; `tests/unit/test_packaging_specs.py` and `tests/unit/test_footprint_policy.py` pass; ruff, format and `ty` clean; `scripts/check_doc_paths.py` ok.

## Risks

- A PyInstaller build takes minutes; the job must not be on the critical path of every Python matrix leg, and its cache must not hide a stale bundle.

## Phase log (2026-10-25)

**Nothing here has been executed.** The repository has no remote, so no workflow
has ever run; every statement below describes the file, not a result.

Added the `bundle` job to `.github/workflows/ci.yml` (`runs-on: windows-latest`,
its own job rather than a step in the `python` matrix, so a multi-minute
PyInstaller build is not repeated three times and a red bundle does not hide the
test-matrix result). Steps, in order: install Python 3.13 and `uv sync --locked`
with `DFS_SYNC_EXTRAS` (maturin builds `dfs.dfs_core`), `uv pip install
"pyinstaller>=6"` as its own step so a failed install fails by name instead of
turning the build into a skip, `uv run pyinstaller packaging/kokertechdfs.spec
--noconfirm` and then `packaging/dfs.spec` (GUI first: its spec cleans
`dist/kokertechdfs`, the engine-only spec writes `dist/dfs`), a `pwsh` step that
runs `dist/kokertechdfs/dfs.exe --version` and `dist/dfs/dfs.exe --version` and
throws on a non-zero exit or a missing file, a `pwsh` step that starts
`dist/kokertechdfs/KokertechDFS.exe` with `QT_QPA_PLATFORM=offscreen` and passes
when the process is **still running after 10 s** (a windowed binary does not exit
on its own, so staying alive is the pass condition; exiting first is the
`ModuleNotFoundError` the old bundle produced), `python
scripts/check_footprint.py --check` for REL-10's ceiling, and
`actions/upload-artifact` of `dist/kokertechdfs/` with `if-no-files-found:
error`.

The Phase 1 box stays unticked: the job was not run against `cfc9e38~1`, so "it
fails on the pre-fix spec" is unconfirmed. Phase 3's `b63f255` run is likewise
outstanding.

Updated 2026-10-26: the YAML now parses (`yaml.safe_load`, jobs as listed above),
and the spec and footprint tests that cover the same scripts pass locally. That
is a statement about the file, not about a run: a GitHub runner has never
executed it, because the repository still has no remote.
