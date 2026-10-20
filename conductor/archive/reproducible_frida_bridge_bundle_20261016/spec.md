# Specification: Reproducible frida bridge bundle

**Track type:** `refactor` · **Rank 8** · **Findings:** F-5 (scan report §6, ranked §8.4 #8)

## Overview

`dfs/modules/runtime/_bridge/java-bridge-preamble.js` is a **474 KB,
9,912-line** frida-compiled bundle of the `frida-java-bridge` npm package. It is
the largest non-binary artifact in the repository (~12% of all text bytes) and it
ships inside the Python package, loaded via `_BRIDGE_ASSET` in
`dfs/modules/runtime/frida_manager.py:10` and described at `:171`.

There is no way to rebuild it. A tree-wide search for
`java-bridge-preamble|frida-shim|esbuild` returns only `frida_manager.py` and the
file itself: **no build script, no `package.json`, no lockfile** for the input
graph. The provenance is documented in a docstring, which is good — but a
docstring is not a build.

Two consequences: when `frida-java-bridge` ships a security fix there is no in-tree
path to the new bundle, and an unreproducible 474 KB blob inside a security tool is
a supply-chain unknown.

## Scope decision (report §8.2 — a resolved disagreement, not an oversight)

The scanner proposed adding a Node toolchain with CI drift detection. The on-call
maintainer persona disagreed: it is a generated vendored file that works, and
adding a Node toolchain to a Python/Rust repository costs more than the drift risk
it prevents. The resolution recorded in report §8.2 is:

> **Pin now, script later.** Record the exact upstream `frida-java-bridge` version
> and a reproducible build snippet in a comment beside the asset, and add the Node
> build only when the bundle next needs updating — at which point the cost is
> justified by a real need rather than a hypothetical one.

This spec implements that resolution. A full Node build is explicitly **not** in
scope for this track; it is phase 3, gated on a real need.

## Goals

1. The bundle's provenance is exact and checkable — version, not "the npm package".
2. The recipe to rebuild it exists in-tree, so the next update is a known procedure.
3. No Node toolchain is added to the repository for a file that currently works.

## Requirements

- **R1** (F-5): record the **exact upstream version** of `frida-java-bridge` the
  committed bundle was built from, beside the asset.
- **R2** (F-5): record a **reproducible build snippet** (the frida-compile /
  esbuild invocation) beside the asset, so the update procedure is not folklore.
- **R3** (F-5): state the bundle's integrity so change is detectable — a hash
  recorded where a maintainer will see it.
- **R4** (F-5): do **not** hand-edit the bundle (`conductor/tool_use_rules.md`
  rule 6).
- **R5** (F-5): add the Node build (a `tools/frida-bridge/` with a pinned
  `package.json` and a CI drift check) only when the bundle next needs updating.
  Record that trigger explicitly so it is a decision, not a forgotten intention.
- **R6**: the committed bundle stays committed, so the package remains installable
  without Node.

## Non-Functional Requirements

- No runtime dependency added. Python and Rust builds unchanged.
- The generated file keeps its CRLF-only, no-final-newline properties if that is
  what upstream emits — this track does not "tidy" generated output.

## Dependencies

- **Rank 2** in the sense that a drift check needs CI; but per the scope decision,
  no automated drift check is built here, so this track has no hard dependency.

## Acceptance Criteria

- [ ] The exact upstream version is recorded beside `java-bridge-preamble.js` (grep-able, not prose buried in a docstring).
- [ ] A reproducible build snippet is recorded in-tree.
- [ ] `ls -l dfs/modules/runtime/_bridge/java-bridge-preamble.js` → the file is present, unchanged, and still committed.
- [ ] `grep -rl java-bridge . --exclude-dir=.venv --exclude-dir=target` → shows the asset, `frida_manager.py`, and the new provenance note.
- [ ] The trigger condition for building the Node toolchain is written down (R5).
- [ ] Changes recorded under `## [Unreleased]` in `CHANGELOG.md`.
