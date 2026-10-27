# Feature Specification: Write the snapshot key with owner-only permissions

## Overview

`dfs/modules/forensics/snapshot.py:127` creates `<output>.key` with `key_path.write_bytes(key)` and no `os.chmod` or `os.open` mode. Under the usual umask 022 the AES-256-GCM key is left at 0644 beside the ciphertext, so on a shared workstation any local account can read the key and decrypt the snapshot it exists to protect. `dfs/core/http.py:84` already does the equivalent job correctly with `os.chmod(path, 0o600)`.

## Goals

- Create the key file with owner-only permissions from its first byte, not after the fact.

## Scope

**In:** `dfs/modules/forensics/snapshot.py` and a test for the key's mode.
**Out:** the encryptor itself and the `.meta.json` file, which carries no key material.

## Acceptance criteria

- [ ] `pytest tests/unit/test_forensics_snapshot.py -k key_mode` — create an encrypted snapshot in `tmp_path` and assert `stat.S_IMODE(key.stat().st_mode) & 0o077 == 0` on POSIX.
- [ ] No window exists between creation and the restrictive mode, because the file is created with that mode.
