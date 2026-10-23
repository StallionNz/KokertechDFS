# Feature Specification: A case bundle must be self-contained

## Overview

A case is this project's unit of transfer: the directory an examiner hands over, and the thing a
report claims to describe. Artifact registration currently accepts a path from anywhere and
records it verbatim when it lies outside the case. `dfs/core/_case_artifacts.py:358` reads:

- `stored_path = str(resolved.relative_to(case_dir.resolve()))`
- `except ValueError: stored_path = str(resolved)`

So an artifact registered from `C:/tmp/export.csv` is stored as that absolute path. The case then
verifies on the machine that registered it and nowhere else, because the manifest points at a disk
the recipient does not have. A re-hash also reads whatever sits at that path *now*, so replacing the
file outside the case silently changes what `verified` refers to. The bundled record keeps claiming
`verified` either way.

This is scan finding F-10 in `SCAN_REPORT_Dfs_20261021.md` §6, tagged `[upgraded]` (the capability
stays; its quality class changes from "verifies here" to "verifies anywhere").

## Goals

- An artifact that a case cannot carry is refused at registration, by name, instead of stored as an
  absolute path on the examiner's machine.
- Every artifact in a fresh case resolves inside the case root, so a copied bundle verifies without
  the originating host.
- A legacy case that already holds an absolute path is reported as not verifiable inside the bundle,
  rather than re-hashed and reported `verified`.

## Scope

**In:** `register_case_artifact` / `register_case_artifact_with_status` in
`dfs/core/_case_artifacts.py`, the error they raise, the verification path that consumes
`artifact.path`, and the tests that pin all three.

**Out:** the acquisition paths. `dfs/core/device.py` and the module pull paths already copy into the
case before registering, so they are the evidence that refusal breaks nothing; they are verified,
not changed. Choosing between refusal and copy-into-`external/` is in scope only as a decision this
plan records before it codes — the default is refusal, because a copied-in file with an ambiguous
provenance is a worse record than a named error.

## Acceptance Criteria

- [x] Registering a path outside `case_dir` raises an error whose message names both the artifact
      path and the case root; no manifest entry is written.
- [x] Every artifact registered while running the existing acquisition test suite resolves to a path
      inside its case root (`artifact.path` is relative and joins back into the case).
- [x] Verifying a case that already contains an absolute `artifact.path` reports it as not verifiable
      inside the bundle (a named status), and does not re-hash the external file and call it
      `verified`.
- [x] The acquisition paths (`dfs/core/device.py` pull/push, the module pull flows) are unchanged
      and their tests pass.
- [x] The decision between refusal and copy-in is written into this track's plan with its reason.

## Verification

- `pytest tests/unit/test_case_store.py tests/unit/test_case_integrity_custody.py tests/unit/test_case_management.py`
- New test: register from a `tmp_path` outside the case and assert the error names both paths.
- New test: a manifest entry with an absolute path verifies as not-inside-the-bundle.
- `python -m pytest -m "not integration"` for the regression floor.
