# Feature Specification: Reject Windows device names and trailing dots in archive members

## Overview

`validate_archive_member` at `dfs/core/path_safety.py:49` rejects absolute paths, drive letters, `..` components and empty parts, and `ensure_child_path` then resolves the destination under the output directory. Nothing rejects the Windows device names (`CON`, `NUL`, `PRN`, `AUX`, `COM1`-`COM9`, `LPT1`-`LPT9`) or names ending in a dot or a space, which Win32 normalises at open time — after `resolve()` has accepted the path. On Windows `assets/NUL` opens the device instead of a file in the output directory, and `assets/evidence` plus `assets/evidence.` resolve to one destination, so the second member overwrites the first while the result lists two extracted paths.

## Goals

- Refuse a member that Win32 would open as a device or normalise onto another member.
- Name the offending component and the reason in the refusal.

## Scope

**In:** `dfs/core/path_safety.py`'s member validation.
**Out:** POSIX-only naming restrictions, which do not apply on the platforms this check protects.

## Acceptance criteria

- [ ] `pytest tests/unit/test_path_safety_phase4.py -k windows_names` — `validate_archive_member("assets/NUL")` and `("assets/x.")` raise `ValueError`; the check is skipped or scoped by `os.name` if it is platform-specific.
- [ ] A normal member such as `assets/evidence.txt` is still accepted.
