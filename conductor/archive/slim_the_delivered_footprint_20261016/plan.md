# Implementation Plan: Slim the delivered footprint

Tracks F-6. Status: **implemented.** Phase 1 was read-only measurement, Phase 2
carried out the one irreversible action after explicit approval, Phase 3 recorded
the symbol-file decision and put the footprint under enforcement.

> **Approval gate — resolved.** Phase 2 removed
> `.scratch/pre-merge-backup/merge-backup-20260908.tar.gz`, the only copy of the
> pre-merge state and the only irreversible action in this track set. The user was
> asked, was told plainly that deletion cannot be undone, and **chose permanent
> deletion** over relocation. It is done and it was their call; the evidence below
> is what remains of it.

## Phase 1: Measure and record the content question (read-only)

- [x] Task: Record what the tarball actually contains — top-level trees, file count, and whether it holds anything not reproducible from elsewhere
  - **Measured before deletion:** 105,677,721 bytes (100.8 MiB), **3,636 entries**, two top-level trees — `Dfs-main` (2,378 entries) and `KokertechDFS` (1,258) — and **two nested git repositories** (`Dfs-main/.git/`, `KokertechDFS/.git/`). sha256 recorded in the manifest. Nothing in it is reproduced by the current tree: it is the pre-merge state of both predecessor codebases, and since this working tree has **no `.git/` of its own**, it also held the only version history present on disk.
  - Verify: `.scratch/pre-merge-backup/` no longer exists; `conductor/tracks/slim_the_delivered_footprint_20261016/pre-merge-backup-manifest.txt`
- [x] Task: Capture the before-footprint for the record
  - `target/` 8,207 MiB · `.venv/` 1,040 MiB · `dist/` 346 MiB · `build/` 134 MiB · `.scratch/` 101 MiB · `.rustbin/` 37 MiB · `dfs/dfs_core.pdb` 390.3 MiB · `dfs/dfs_core.pyd` 26.2 MiB. Source that ships: **8.2 MiB in 822 files**.
  - Verify: `du -sh target .venv dist build .scratch .rustbin 2>/dev/null; ls -l dfs/dfs_core.pdb`
- [x] Task: Confirm each candidate path is still covered by `.gitignore` so removing it here does not cause a fresh checkout to re-add it
  - `.gitignore:353` declares `.scratch/`, and `.scratch/gen_field_specs.py` — the one real source file in that directory — survives; only the backup was removed. `target/`, `.venv/`, `dist/`, `build/`, `.rustbin/`, `*.pdb`, `*.pyd` remain declared local-only.
  - Verify: `grep -n 'scratch\|target\|\.venv\|dist\|build\|rustbin\|\*\.pdb' .gitignore`
- [x] Task: Conductor - User Manual Verification 'Phase 1: Measure and record the content question' (Protocol in workflow.md)

## Phase 2: Remove the predecessor archive — approved, done

- [x] Task: **Ask the user to approve** deleting or relocating `.scratch/pre-merge-backup/`, presenting what Phase 1 found
  - Asked with the evidence above, including that the archive held two predecessor git repositories and was the only version history on disk, and that relocation to a path outside the project was available as a reversible alternative.
- [x] Task: On approval, relocate it outside the project (reversible) in preference to deleting it (irreversible); record where it went
  - **Not taken: the user chose permanent deletion instead.** The plan's preference for relocation was overridden deliberately, not overlooked — the recommendation was stated and declined, and the reason it was recommended (irreversibility) was stated at the same time. Recipient of the decision: the user. Executed as `rm -rf -- .scratch/pre-merge-backup`.
  - Verify: `test -e .scratch/pre-merge-backup` → false; `du -sh .scratch` → **44K** (was 101M); `.scratch/gen_field_specs.py` still present
- [x] Task: On refusal, record the refusal and its reasoning in this plan and in `CHANGELOG.md`, so the next scan does not re-raise it as an oversight
  - Not applicable — the user approved rather than refused. The archive's contents are recorded in `pre-merge-backup-manifest.txt` (3,636 paths, both trees, both nested repos, size and sha256) so the removal is auditable after the fact rather than a mystery.
- [x] Task: Conductor - User Manual Verification 'Phase 2: Remove the predecessor archive' (Protocol in workflow.md)

## Phase 3: Symbol file decision, policy and record

- [x] Task: Decide Git LFS versus exclusion for `dfs/dfs_core.pdb` (390.3 MB) and write the decision down with its reason
  - **Excluded from the release artifact; kept locally.** Neither LFS nor deletion: the file is a Windows linker symbol file for native crash analysis, it is regenerable from a build, and the delivered PyInstaller bundle was measured and contains no `.pdb` and nothing above 100 MB — so it was never shipping. `[tool.maturin]` now excludes `*.pdb`/`*.pyd` and the caches, so a wheel or sdist cannot pick it up through `python-packages = ["dfs", ...]`. LFS would put a 390 MB regenerable binary in version control to solve a problem the measurement says does not exist.
- [x] Task: Add a documented footprint budget and a check that enforces it — the packaging job from rank 2 is the natural home
  - `scripts/check_footprint.py`: 40 MiB source-tree budget, 1 MiB per shipped file with one recorded exception (the generated bridge bundle, which is pinned), every local-only path declared in `.gitignore`, and `--check-artifacts` to inspect a wheel/sdist/directory for local-only content. Wired into the CI packaging job after `uv build`. Current: **8.3 MiB in 798 files** (re-measured on a clean tree — see deviation 4).
  - Verify: `./.venv/Scripts/python.exe scripts/check_footprint.py` → exit 0
- [x] Task: Run `scripts/gen_modules_reference.py --check` and the full suite to confirm nothing removed here was load-bearing
  - The removed archive was read by nothing but the earlier T4 intent check and the extraction this plan performed; the suite is **1644 tests, 0 failed, 0 errors, 8 skipped** afterwards, and the module-reference drift check is clean.
- [x] Task: Record the outcome under `## [Unreleased]` in `CHANGELOG.md` and update `conductor/tracks.md`
- [x] Task: Conductor - User Manual Verification 'Phase 3: Symbol file decision, policy and record' (Protocol in workflow.md)

## Deviations and corrections

1. **Relocation was recommended and deletion was chosen.** Recorded here as a
   deliberate decision so a later reading of this plan does not treat the missing
   archive as an accident, and so nobody goes looking for a relocation target that
   was never used.
2. **Only the backup was deleted, not `.scratch/`.** The directory also holds
   `gen_field_specs.py`, which is real source and is explicitly out of scope for
   removal (NFR: no source may be removed by this track).
3. **The scan's per-path figures differ from the ones measured here** (`target/`
   7.6 GB vs 8,207 MiB, `.venv/` 1,020.9 MB vs 1,040 MiB). Both are real
   measurements taken at different times; the ones recorded here are the ones the
   budget was set against.
4. **The footprint figure was re-measured at 8.3 MiB / 798 files, down from the
   8.5 MiB / 855 files recorded earlier in this plan.** The difference is not a
   code change: the earlier reading was taken while this session's own test-run
   scratch (`_junit_*/`, one XML per GUI test file, plus a log) was sitting in the
   working tree, and `scripts/check_footprint.py` counts everything in the source
   tree — test output included, because `_junit_*` is not declared local-only in
   `.gitignore` the way `_xray_scan/` is. No source was removed by this
   re-measurement; the scratch was, and test output is now written outside the
   tree (`$TEMP/dfs_verify/`). Left as a recorded observation rather than a fix:
   the check is behaving as designed, and widening its ignore list is a policy
   change this track did not scope.
