# Feature Specification: Keep the private evidence copy inside the case, not the system temp directory

## Overview

`dfs/core/sqlite_io.py:99` creates `copy_dir = pathlib.Path(tempfile.mkdtemp(prefix="dfs-evidence-"))`
and copies the database into it (`:102`). The only deletion is in
`_PrivateCopyConnection.close`, so a process killed mid-parse leaves a complete
cleartext copy of the evidence in `%TEMP%`/`/tmp` — outside the case, the manifest and
the bundle, and recorded by no acquisition log.

## Goals

- A private read copy of evidence never outlives the read, including when the
  process is interrupted.
- Any copy that does exist stays inside the case's custody boundary, so an
  examiner can find it.

## Scope

**In:** `dfs/core/sqlite_io.py` copy creation and cleanup, plus the callers that pass
a case directory.
**Out:** the `read_only_uri` connection itself and the evidence files on disk.

## Acceptance criteria

- [ ] A test opens a WAL database in a child process, terminates it mid-read, and asserts no `dfs-evidence-*` directory survives in `tempfile.gettempdir()`.
- [ ] The copy is created under a case-owned directory (or registered with `atexit`) so an interrupted run still cleans up.
- [ ] A normal read still closes and removes the copy exactly once.
