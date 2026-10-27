# Feature Specification: Do not turn an arbitrary directory into a case store when a scope is created

## Overview

`dfs/modules/exploitation/authorization.py:217` calls `_record_scope(scope, case_dir, dry_run=dry_run)`,
which reaches `CaseStore.open`, and `dfs/core/_case_store.py:215` begins with
`case_dir.mkdir(parents=True, exist_ok=True)` followed by `store._initialize_schema()`.
A typo'd `--case-dir` therefore becomes a case workspace: the exploit trail is written
there, and `report integrity` / `case record` / the GUI case view on that path report
`empty` instead of "this is not a case". The existing test only covers a path that is
already a file.

## Goals

- Writing an exploit trail requires an existing case, and a non-case directory is
  refused by name before anything is created.
- A refused write leaves the directory exactly as it was.

## Scope

**In:** `create_scope`/`_record_scope` in `dfs/modules/exploitation/authorization.py`, `CaseStore.open` behaviour for callers outside the case lifecycle, and the exploit CLI's `--case-dir` handling.
**Out:** case creation through `dfs case init`, which legitimately creates the store.

## Acceptance criteria

- [ ] `create_scope(case_dir=<fresh empty tmp dir>)` raises `AuditTrailError` naming the path, and the directory is still empty afterwards; it succeeds today.
- [ ] An existing case workspace still records the scope and its event.
- [ ] The CLI reports the refusal as a message, not a traceback.
