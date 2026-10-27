# Implementation Plan: Bound the number of archive members, not only their bytes

**Track:** cap_archive_member_count_20261025
**Source finding:** SEC-5 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write the failing test named in the finding's `Verify` line and confirm it
      fails for the stated reason: empty members cost nothing against either byte
      budget, so a flood of them extracts without complaint under the lowered cap.

## Phase 2: Fix

- [x] Add `MAX_EXTRACT_ENTRIES` (100,000), checked before each member is written,
      raising `ValueError` that names the cap and the offending member.
- [x] Bound the second extractor too: the tar branch of the USB backup extractor
      enforced the byte ceilings and counted nothing, so the same crafted archive
      reached it. `MAX_BACKUP_ENTRIES` (1,000,000) is checked before each member
      is examined.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and
      `ty check`.

## Risks

- Real device backups with many small files must stay under the ceiling; pick the
  number from the largest realistic case and record the choice in the constant's
  comment.

## Phase log (2026-10-27)

The zip ceiling had landed earlier; it is now pinned by
`tests/unit/test_archive_extraction_limits.py`:
`test_member_count_ceiling_refuses_an_inode_flood` (the refusal names the
`5-member ceiling`, so a partial extraction cannot be mistaken for an archive
that simply had fewer members), `test_member_count_at_the_ceiling_still_extracts`
and `test_the_member_count_ceiling_is_a_named_constant`.

What was still missing was the *other* extractor. `_extract_raw_backup` called
tar member names "attacker-supplied" and bounded their bytes through
`copy_entry_bounded`, but counted nothing: a tar of millions of empty members
passed every check and the run filled the volume's inode table. It now refuses
before examining member `MAX_BACKUP_ENTRIES + 1`, with the same message shape as
the zip path. Pinned by `tests/unit/test_usb_backup_content_paths.py`:
`test_tar_extraction_refuses_more_members_than_the_ceiling` and
`test_tar_extraction_at_the_member_ceiling_still_extracts`.

Both numbers are judgements, and both constants say so. The backup ceiling is ten
times the APK's because a legitimate `/data` backup holds far more members than
any APK; that is the one number in this track with no measurement behind it.
