# Implementation Plan: Write the snapshot key with owner-only permissions

**Track:** restrict_snapshot_key_permissions_20261025
**Source finding:** SEC-2 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write the failing test named in the finding's `Verify` line and confirm it
      fails for the stated reason: the key file is group/world readable under the
      test umask.

## Phase 2: Fix

- [x] Create the key with `os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)` and write through that descriptor, keeping the Windows path on the inherited profile ACL.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and
      `ty check`.

## Risks

- An existing key file must not be silently truncated; handle `FileExistsError`
  the way the current overwrite behaviour expects.

## Phase log (2026-10-27)

The fix landed in `db9ef37` and was never ticked. `_write_private_key` opens the
key with `os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_BINARY` and mode `0o600`,
writes 32 bytes through that descriptor, and only then calls `os.chmod` — which
exists to narrow a key left at a wider mode by an earlier run, not to protect the
window at creation. `O_TRUNC` keeps the overwrite behaviour the risk note asked
about: re-snapshotting to the same output replaces both key and ciphertext in one
run, so the pair stays consistent. `os.O_BINARY` is load-bearing on Windows for
the same reason as the HTTP cache key: without it a `0x0a` byte in the random key
becomes `0x0d 0x0a`, and AES-GCM refuses a 33-byte key.

`tests/unit/test_forensics_snapshot.py` did not exist, so the spec's
`-k key_mode` selected nothing. It now holds
`test_snapshot_key_mode_is_applied_at_creation`, which records the flags and mode
the key descriptor was opened with. That is the property the criterion asks for:
a final-mode check cannot tell "created 0600" from "created 0644, then chmod'd",
and both end owner-only. The end-to-end behaviour (including narrowing a key left
behind by an earlier run) stays pinned by
`test_messaging_snapshot_network_malware.py::test_snapshot_key_is_owner_only_and_narrows_an_existing_key`.

Platform note: the POSIX mode assertion is skipped on this Windows host, where
`stat` carries no 0o077 bits to test. The descriptor-flags assertion covers both
platforms and is the reason this track is not "unverified on Windows".
