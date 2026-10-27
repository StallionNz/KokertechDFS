# Feature Specification: Give a directory pull the same partial-then-publish rule

## Overview

`dfs/modules/exploitation/adb_tcp/extractor.py:406` still hands adb the final
destination — `[self._adb_path, "-s", target, "pull", remote_dir, str(local_dir)]` —
and returns `True, local_dir` on exit 0. `pull_file` in the same class now pulls to
`.{name}.part` (line 362) and publishes with `os.replace` (line 371). A pull cut off by
a timeout or an unplug therefore leaves part of the tree at the path the caller treats
as the extracted artifact, and a retried pull merges into it.

## Goals

- A failed, timed-out or interrupted directory pull leaves no partial tree at the
  destination.
- A successful pull publishes the tree in one step, so a reader never sees a
  half-populated directory it cannot distinguish from a complete one.

## Scope

**In:** `pull_directory` in `dfs/modules/exploitation/adb_tcp/extractor.py` and its
unit test.
**Out:** `pull_file` (already fixed), `AdbClient.pull`, and the device-side commands.

## Acceptance criteria

- [ ] A `pull_directory` test mirroring `test_a_failed_pull_file_leaves_no_truncated_image` fails against today's code and passes after the fix.
- [ ] When the transfer fails or times out, the destination holds no file, and no `.<name>.part` directory survives.
- [ ] On success the destination appears only via `os.replace` of the completed `.part` directory.
