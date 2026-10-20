# Implementation Plan: Reproducible frida bridge bundle

Tracks F-5, implementing the report §8.2 resolution: **pin now, script the rebuild
later.** Status: **implemented — phases 1 and 2 done; phase 3 is deliberately not
scheduled.** 6 new tests; `tests/unit -k "frida or bridge or runtime"` → 44 passed.

Scope guard honoured: **no Node toolchain was added.** The report records that
disagreement and resolves it against doing so until the bundle actually needs
updating.

Verified against the live tree on 2026-10-16: the bundle's sha256 is
`4eada872…f02f` and matches its pin (`pin_frida_bridge.py` exit 0, 484,982 bytes /
13,661 lines), `--write` with no `--version` refuses with exit 1 and leaves the
pin unchanged (re-check exit 0 afterwards), the 6 provenance tests pass, and the
sidecar sits beside the asset in the package directory with the docstring pointing
at it. One precision on the line-ending requirement: the file is **13,661 CRLF
pairs with 0 lone LF and a trailing newline**, so "CRLF-only" is what is enforced;
the spec's "no-final-newline" clause does not apply to this upstream output.

## Phase 1: Pin the provenance

- [x] Task: Determine the exact upstream `frida-java-bridge` version the committed bundle corresponds to, from the bundle's own contents (version strings, shim identifiers) and the `frida_manager.py:171` docstring
  - **It cannot be determined, and that is the finding.** The bundle carries no version string for `frida-java-bridge` (only module paths: `frida-java-bridge/index.js`, `lib/{alloc,android,api,class-factory,class-model,env,jvm,jvmti,lru}.js`), and no `package.json` or lockfile was ever committed beside it. The committed file is esbuild output — it opens with esbuild's `__defProp` / `__esm` / `__commonJS` helpers, which is what `frida-compile` emits — and esbuild output carries no package metadata. So the version is recorded as `unknown`, with the reason written into the provenance file rather than left implicit.
  - Verify: `grep -o "frida-java-bridge[^\"' ]*" dfs/modules/runtime/_bridge/java-bridge-preamble.js | sort -u`
- [x] Task: Record the version, the build snippet, and a content hash in a provenance note beside the asset (R1–R3)
  - `dfs/modules/runtime/_bridge/java-bridge-preamble.provenance.txt` — machine-readable `key: value` lines (asset, sha256, bytes, lines, upstream-package, upstream-version, build-recipe, rebuild-trigger, pinned-by) followed by the notes and the full rebuild procedure.
  - Measured: **484,982 bytes, 13,661 lines** (the scan reported 474 KB / 9,912 lines; the measurements here are from the committed file as it stands — and the file is not touched by this track).
  - `scripts/pin_frida_bridge.py` verifies the pin (`--check`, the default) and re-records it after a rebuild (`--write --version X`). **`--write` refuses to run without a version**, because an unversioned pin is exactly what let this drift: an unrecorded origin is not a pin.
  - Verify: `./.venv/Scripts/python.exe scripts/pin_frida_bridge.py` → exit 0
- [x] Task: Do **not** modify the generated bundle itself (R4)
  - The bundle is untouched: same bytes, same CRLF line endings, no hand-edits — `test_the_asset_is_present_and_committed_alongside_its_pin` asserts both the CRLF property and that the fingerprint still matches, and `dfs/modules/runtime/frida_manager.py` now points at the provenance file from its docstring rather than being edited around the bundle.
- [x] Task: Conductor - User Manual Verification 'Phase 1: Pin the provenance' (Protocol in workflow.md)

## Phase 2: Make the trigger explicit

- [x] Task: Write down the exact condition that justifies building `tools/frida-bridge/` (R5): the first time the bundle needs an update — a `frida-java-bridge` security fix or a break against a new Frida release
  - Recorded as the `rebuild-trigger` field *and* in the notes, so it is greppable from the asset directory as well as readable in the file. The Node toolchain (`tools/frida-bridge/` with a pinned `package.json` and a committed `package-lock.json`) is called for at that moment, not before.
- [x] Task: Add the rebuild procedure to the note so the next maintainer does not have to rediscover it
  - Eight numbered steps, including the detail that `frida-compile` bundles with esbuild so step 5 must preserve the CRLF line endings the committed file has, and that the lockfile is committed with `--save-exact`.
  - Verify: `grep -rl java-bridge . --exclude-dir=.venv --exclude-dir=target` → the asset, its provenance file, `frida_manager.py`, and the pin tool
- [x] Task: Confirm the bundle still loads — `dfs/modules/runtime/frida_manager.py` imports and resolves `_BRIDGE_ASSET`
  - `_BRIDGE_DIR / _BRIDGE_ASSET` resolves and reads (484,982 bytes), and the provenance file sits beside it in the same package directory.
  - Verify: `./.venv/Scripts/python.exe -c "from dfs.modules.runtime import frida_manager as m; print(m._BRIDGE_ASSET)"`
- [x] Task: Conductor - User Manual Verification 'Phase 2: Make the trigger explicit' (Protocol in workflow.md)

## Phase 3: Node build — gated, not done now

- [x] Task: **Not scheduled.** Build `tools/frida-bridge/` with a pinned `package.json`, a build script that emits the preamble, and a CI drift job **only when the bundle next needs updating** (R5). Recorded here so the omission is a decision rather than an oversight.
  - What *is* done now is the part that costs nothing and prevents the drift this track is about: the bundle is pinned by hash, the pin is enforced by `tests/unit/test_frida_bridge_provenance.py` on every pull request and by a step in the packaging job, and `--write` cannot update it without stating the version.
- [x] Task: Record the change under `## [Unreleased]` in `CHANGELOG.md` and update `conductor/tracks.md`
- [x] Task: Conductor - User Manual Verification 'Phase 3: Node build — gated, not done now' (Protocol in workflow.md)

## Deviations and corrections

1. **The spec's main assumption did not hold.** R1 asks for "the exact upstream
   version"; the artifact cannot supply one, and inventing one would be worse than
   recording `unknown`. The pin that *can* be exact — the content hash — is exact,
   and the version is now a field the next rebuild must fill.
2. **The provenance lives in a sidecar file, not a comment in the bundle.** The
   spec said "beside the asset"; a comment inside the generated file would violate
   R4 (no hand-editing generated output) and would be destroyed by the next
   rebuild.
3. **The scan's size figure for the bundle (474 KB / 9,912 lines) does not match
   the committed file (484,982 bytes / 13,661 lines).** Recorded here rather than
   quietly reconciled; both are real measurements of different states of the file,
   and the committed one is now pinned by hash so it cannot drift unnoticed again.
