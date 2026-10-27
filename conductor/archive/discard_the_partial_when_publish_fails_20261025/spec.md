# Feature Specification: Remove the partial when publishing fails

## Overview

`dfs/core/adb.py:327` calls `os.replace(partial, local_path)` after the
`try: self.run(...) except BaseException: discard_partial_transfer(partial); raise`
block, so only a failing `self.run` discards anything. If `os.replace` raises — the
destination is a directory, the file is locked, permissions changed mid-pull — the
error propagates but `.<name>.part`, a complete copy of the pulled evidence, stays in
the destination directory: unregistered, absent from the manifest and outside the bundle.

## Goals

- A failed publish leaves no partial copy of the evidence behind.
- Every exit from the transfer either publishes the file or removes the partial.

## Scope

**In:** the publish step in `dfs/core/adb.py` and `discard_partial_transfer`'s use there.
**Out:** the transfer itself and the bundle's handling of registered artifacts.

## Acceptance criteria

- [ ] A unit test monkeypatches `os.replace` to raise and asserts the destination directory holds no file afterwards; it fails today.
- [ ] A successful pull still publishes with one `os.replace` and leaves no `.part`.
- [ ] The original exception's type and message reach the caller unchanged.
