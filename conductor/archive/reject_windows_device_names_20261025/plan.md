# Implementation Plan: Reject Windows device names and trailing dots in archive members

**Track:** reject_windows_device_names_20261025
**Source finding:** SEC-6 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write the failing test named in the finding's `Verify` line and confirm it
      fails for the stated reason: `assets/NUL` and `assets/x.` are accepted.
- [x] Found while reproducing: `assets/x ` (trailing *space*) was accepted **and
      returned as `assets/x`** — the caller was handed a different member's path.

## Phase 2: Fix

- [x] In `validate_archive_member`, reject a component whose stem is a reserved
      device name case-insensitively, and reject any component ending in `.` or a
      space, naming the component and the reason.
- [x] Validate the name Win32 will see: `_member_name_text` normalises separators
      without stripping, because the strip in `validate_user_path_text` ran before
      the component check and erased the trailing space it was meant to catch.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and
      `ty check`.

## Risks

- Legitimate APKs contain names with dots inside them; anchor the trailing-dot
  check to the component's end and test a normal `name.ext` member.

## Phase log (2026-10-27)

The device-name and trailing-dot checks had landed, pinned for the dot case only
by `test_archive_member_with_two_dots_inside_a_filename_is_not_traversal`. The
trailing *space* case was still open in the code, not just in the tests:
`validate_user_path_text` strips, and it ran before the component check, so
`assets/x ` passed and came back as `assets/x` — exactly the silent overwrite the
finding describes, with a result that lists a path the archive never contained.
`_member_name_text` normalises separators and refuses blank or control-character
names without stripping, so the check sees the name Win32 will open.

Pinned by `tests/unit/test_path_safety_phase4.py`:
`test_windows_names_are_refused_in_archive_members` (`NUL`, `CON.txt`,
`nul.txt`, `COM1`, `LPT9`, `PRN.tar.gz`) and
`test_windows_names_trailing_space_is_refused_not_stripped` (`x.`, `x `,
`evidence.`, plus `evidence.txt` and `v1.2/notes.md` still accepted).

The check is deliberately unconditional rather than gated on `os.name`: a bundle
built on Windows and extracted on POSIX must refuse the same members, or the same
archive yields different evidence on two platforms. The cost is that a POSIX-only
name such as `aux.c` is refused too, and because the refusal raises, that member
fails the whole unpack with a named reason rather than extracting to a device.
