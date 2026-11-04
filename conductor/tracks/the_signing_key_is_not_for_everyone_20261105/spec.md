# Feature Specification: The signing key is not for everyone

## Overview

`generate_examiner_keypair` (`dfs/modules/reporting/chain_of_custody.py:156`) writes the
examiner's private key with `priv_path.write_bytes(priv_bytes)` (`:176`). `write_bytes`
creates the file with the process umask — `0644` under the usual `022` — so the key that
authenticates every signed report and every certification is readable by every account on
the workstation. It is unencrypted PKCS8. `dfs/modules/forensics/snapshot.py:46-63`
already does this correctly for the snapshot key: `os.open(..., 0o600)` applies the mode
at creation, and the `chmod` narrows a file left at a wider mode by an earlier run.

The same function pair mislabels its output. `sign_file_with_rsa` writes raw RSA-PSS
bytes (`:205`), and `sign_report_file` names that file `<report>.asc` whenever `armor` is
true — the default — then returns `"armor": armor` (`:266`). A `.asc` is ASCII-armored by
convention: gpg refuses a binary one. Both the file name and the result flag therefore
claim a format the bytes do not have, and a third party who treats `.asc` as armored
rejects a signature that is cryptographically valid.

This is finding F-4 in `SCAN_REPORT_Dfs_20261105.md`. Pass C split it at
implementation and kept one record: the mode is a three-line fix with no format impact,
while the armour changes an output format and needs its own test and release note.

## Goals

- The private key exists with `0600` from the moment the file exists, not after a later
  `chmod` window.
- `armor` describes the bytes that were actually written, and the suffix follows the
  format.

## Scope

**In:** `generate_examiner_keypair`, `sign_file_with_rsa` and `sign_report_file` in
`dfs/modules/reporting/chain_of_custody.py`, and the two call sites that pass a private
key (`dfs_headless_cli/report.py:524-530`, `dfs_headless_cli/_tui_callback_report.py:338`)
only where they depend on the signature's suffix.

**Out:** encrypting the key with a passphrase; rotating keys already on disk; the gpg
branch, which produces a real OpenPGP signature and keeps `.asc`; the verification
algorithm.

## Requirements

- **R1 (F-4a):** the private key is created with `os.open(path,
  O_CREAT|O_WRONLY|O_TRUNC|O_BINARY, 0o600)`, and an existing file is `chmod`-narrowed to
  `0600`. The public key keeps the default mode.
- **R2 (F-4b):** `armor` is true only when the file is ASCII-armored. The RSA branch
  writes `<report>.sig` and returns `"armor": False`; the gpg branch keeps
  `<report>.asc` and `"armor": True`.
- **R3:** `verify_report_signature` verifies a binary `.sig` produced by R2 with its
  public key, unchanged.

## Acceptance criteria

- [x] A test that records the `os.open` call for the private key asserts the mode
  argument is `0o600` and the flags include `O_CREAT` and `O_WRONLY`, and under
  `os.name == "posix"` asserts `stat.S_IMODE(path.stat().st_mode) & 0o077 == 0`. The
  pattern is `tests/unit/test_forensics_snapshot.py:78-99`. It fails today with the
  default `0o666` and a `0644`-under-umask file. —
  `test_the_examiner_key_is_created_owner_only` (2026-11-05).
- [x] A private key that already exists at `0644` is narrowed to `0600` on the next call.
  — `test_a_private_key_left_wider_is_narrowed` (2026-11-05); the meaningful half is
  POSIX-only.
- [x] `sign_report_file(..., armor=True, private_key_path=...)` returns `"armor": False`,
  writes a `.sig` file, and the first byte is not `-`. `armor=False` returns the same
  bytes and the same suffix. — `test_a_private_key_signature_is_binary_and_says_so`
  (2026-11-05).
- [x] `verify_report_signature(report, .sig, public_key)` returns `{"status":
  "verified"}` for that file. — Same test, plus the end-to-end CLI certification test
  (2026-11-05).
- [x] `./.venv/Scripts/python.exe -m pytest tests/unit/test_report_signing.py
  tests/unit/test_chain_of_custody.py tests/unit/test_report_certification.py -q` is
  green, with any assertion that pinned the `.asc` suffix updated to the suffix actually
  written. — 19 passed including `test_forensics_snapshot.py`; the `.asc` assertion at
  `test_report_certification.py:137` is now `.sig` (2026-11-05).
- [x] `CHANGELOG.md` under `## [Unreleased]` names the `.asc` → `.sig` change so a caller
  that scripts the suffix is warned. — Alongside the key-mode half (2026-11-05).

## Decision recorded

**Armour: rename the file, do not invent a format.** Base64-wrapping the PSS bytes in a
self-defined `BEGIN DFS SIGNATURE` block would make `armor` literally true while still
producing something no third-party verifier reads — a third format instead of a fix. The
format this tool writes is binary PSS, and it now says so; only the gpg branch produces
real armour, and only it writes `.asc`.
