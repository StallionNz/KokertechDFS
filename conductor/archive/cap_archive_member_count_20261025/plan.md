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

## Follow-up (2026-10-27): the ceiling is raisable

A ceiling nobody can raise turns a flood bound into a refusal of real evidence,
and the phase log above recorded exactly that gap. `extract_backup` and
`_extract_raw_backup` now take `max_entries: int | None = None`, resolved to
`MAX_BACKUP_ENTRIES` *inside* the extractor rather than bound in the signature —
so the default is still the constant tests and operators can see, and
`test_the_default_member_ceiling_is_still_the_built_in_one` can prove that
omitting the argument is not "unlimited". The CLI exposes it as
`--max-entries` (`IntRange(min=1)`) on `exploit usb backup-extract`.

Pinned by `tests/unit/test_usb_backup_content_paths.py`:
`test_an_explicit_member_ceiling_lets_a_larger_backup_through` (a 5-member
archive refused at 4 and extracted at 5) and the default-ceiling test above; and
by `tests/unit/test_exploit_cli_wrappers.py`:
`test_backup_extract_passes_the_member_ceiling` (`--max-entries 2500000` reaches
the extractor, absence passes `None`).

Deliberately unchanged: the refusal still happens at the ceiling, so the members
before it are already on disk and the result is `success=False` with the
directory half-populated. That is the zip extractor's existing shape, and the
test asserts the partial state instead of pretending the directory is empty.
