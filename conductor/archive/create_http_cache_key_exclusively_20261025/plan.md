# Implementation Plan: Create the HTTP cache key with its final mode, not `chmod` after

**Track:** create_http_cache_key_exclusively_20261025
**Source finding:** SEC-7 in conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md

## Phase 1: Reproduce

- [x] Write the failing test named in the finding's `Verify` line and confirm it
      fails for the stated reason: with `os.chmod` disabled the key is
      group/world readable.

## Phase 2: Fix

- [x] Replace the write and chmod with `os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)` and `os.write(fd, key)`, treating `FileExistsError` like the existing `path.exists()` branch.

## Phase 3: Verify

- [x] Re-run the test: it passes.
- [x] Run the covering test file(s), then `ruff check`, `ruff format --check` and
      `ty check`.

## Risks

- A cache key created by an older version has mode 0600 already; reuse must not
  fail on `O_EXCL`.

## Phase log (2026-10-27)

The `O_EXCL` + `0o600` creation landed earlier and is pinned by
`test_cache_key_is_created_with_owner_only_mode`. That test also asserts the file
is 32 bytes, and while the whole suite was re-run for an unrelated change it
failed once with **33** — a real defect, not a flaky assertion.

`os.open` without `O_BINARY` gives a Windows descriptor in text mode, which
translates `0x0a` to `0x0d 0x0a`. The key is 32 random bytes, so a key
containing a newline — about **one in eight** — was written longer than 32
bytes. AES-256-GCM accepts only 16/24/32-byte keys, so `_encrypt_cache` raised
on every write, `_cache_put` logged `http_cache_encrypt_failed` and returned,
and the HTTP cache quietly stopped caching for that installation. The mode was
correct the whole time; the key was the wrong length.

Fixed by adding `getattr(os, "O_BINARY", 0)` to the creation flags. Existing
installations may already hold a corrupt key, so `_cache_key_bytes` now raises
`HttpError("HTTP cache key at <path> is 33 bytes, expected 32; delete it to
generate a new one")` rather than letting the cipher fail every write — the
file is named, so the operator has one action rather than a silent degradation.

Pinned by `tests/unit/test_http_cache_memory.py`:
`test_a_key_containing_a_newline_byte_is_written_verbatim` (forced with
`os.urandom` returning 32 newlines; failed with 64 bytes before the fix) and
`test_a_corrupt_key_length_is_named_not_swallowed`.

Verified: `pytest tests/unit/test_http_cache_memory.py` 20 consecutive runs, 0
failures; `ruff check`, `ruff format --check` and `ty check` clean.
