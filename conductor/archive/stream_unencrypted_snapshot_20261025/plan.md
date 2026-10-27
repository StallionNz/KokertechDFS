# Implementation Plan: Stream the unencrypted snapshot instead of reading it whole

**Track:** stream_unencrypted_snapshot_20261025
**Source finding:** SEC-8 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write the failing test named in the finding's `Verify` line and confirm it
      fails for the stated reason: the peak allocation tracks the tar's size.

## Phase 2: Fix

- [x] Replace `write_bytes(read_bytes())` with `shutil.copyfile(local_tar, output_path)` (or a chunked loop), and unlink the partial destination when the copy raises.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and
      `ty check`.

## Risks

- The cleanup must not delete a snapshot that completed before the failure, so
  unlink only the path this call created.

## Phase log (2026-10-27)

The copy fix landed in `db9ef37` and was never ticked. `_copy_streamed` copies
with `shutil.copyfile` and unlinks the destination on any `BaseException`.
`tests/unit/test_forensics_snapshot.py` did not exist, so the spec's
`-k streams` selected nothing; it now holds
`test_snapshot_streams_a_large_archive_with_flat_memory`: a 32 MiB archive with a
`tracemalloc` peak below 4 MiB. The fake device's `pull` streams with
`copyfileobj` on purpose, so the fixture copy cannot be mistaken for the peak
the test is measuring.

**Found while verifying, and fixed here:** the `.meta.json` sidecar was written
*before* the archive was copied or encrypted, so a failed copy left a metadata
file describing a snapshot that was never produced — the finding's "failure that
reads as a record", one file over. The sidecar is now written only after the
artifact exists, in both the plain and encrypted branches. Pinned by
`test_a_failed_snapshot_leaves_no_metadata_behind`, which failed before this
change on exactly that assertion.

**Correction to this track's spec:** it says the encrypted branch "already
streams". It does not. `dfs/core/security.py::encrypt_file` still does
`data = path.read_bytes()` before handing the bytes to the Rust AES-GCM binding,
so an encrypted snapshot of a multi-gigabyte archive still peaks at the archive's
size. Fixing that needs streamed AEAD in the extension (chunked frames with a
per-chunk nonce and an authenticated sequence), which is a contract change, not a
one-line copy. It is left as a limitation of this track rather than silently
claimed as fixed.
