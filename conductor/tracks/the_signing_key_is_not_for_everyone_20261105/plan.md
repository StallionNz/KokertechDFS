# Implementation Plan: The signing key is not for everyone

**Track:** the_signing_key_is_not_for_everyone_20261105
**Source finding:** F-4 in SCAN_REPORT_Dfs_20261105.md

## Phase 1: Red test — the key is created world-readable

- [ ] Task: Write a test that records `os.open` while `generate_examiner_keypair` runs
  and asserts the private key's mode argument is `0o600` with `O_CREAT|O_WRONLY`, then
  asserts `stat.S_IMODE(...) & 0o077 == 0` under `os.name == "posix"`. It must fail with
  the default `0o666` and a `0644` key; mirror
  `tests/unit/test_forensics_snapshot.py:78-99`, which already pins the snapshot key the
  same way.
- [ ] Task: Add the second control as a test: a private key left at `0644` by an earlier
  run is narrowed on the next call, because `O_TRUNC` alone keeps the old mode.

## Phase 2: Create the key narrow

- [ ] Task: Move `_write_private_key` out of `dfs/modules/forensics/snapshot.py:46` into
  the shared core layer as `write_private_key`, and import it from both
  `snapshot.py` and `chain_of_custody.py` so the owner-only rule has one implementation.
  `test_forensics_snapshot.py` patches `snapshot_module.os.open`, which resolves to the
  `os` module itself, so the recording test keeps working after the move.
- [ ] Task: Use it in `generate_examiner_keypair` for the private key only; leave the
  public key's `write_bytes` as it is, because a public key is meant to be shared.
- [ ] Task: Re-run the snapshot and custody tests before continuing, so the extraction is
  proven to change no behaviour.

## Phase 3: Red test — `armor` does not describe the bytes

- [ ] Task: Write a test that signs a report through `sign_report_file(..., armor=True,
  private_key_path=...)` and asserts the returned `"armor"` is `False`, the signature
  path ends in `.sig`, and the first byte is not `-`. It must fail today: the path is
  `.asc` and `"armor"` is `True` while the bytes are raw PSS.
- [ ] Task: Extend it to verify the written file with `verify_report_signature` and the
  matching public key, so the format change is proven still verifiable.

## Phase 4: Make the flag true

- [ ] Task: In the RSA branch of `sign_report_file`, write `.sig` and return
  `"armor": False`; keep `.asc` and `"armor": True` on the gpg branch, which produces a
  real OpenPGP signature. Record the decision in the docstring rather than leaving a
  parameter that silently does nothing.
- [ ] Task: Check the two private-key call sites for a suffix dependency —
  `dfs_headless_cli/report.py:524-530` and `dfs_headless_cli/_tui_callback_report.py:338`
  — and update any message or manifest field that names `.asc`.
- [ ] Task: Add the `CHANGELOG.md` `## [Unreleased]` entry naming the `.asc` → `.sig`
  change.

## Phase 5: Verify

- [ ] Task: Run `./.venv/Scripts/python.exe -m pytest tests/unit/test_report_signing.py
  tests/unit/test_chain_of_custody.py tests/unit/test_report_certification.py
  tests/unit/test_forensics_snapshot.py -q`.
- [ ] Task: Exercise the user-facing path: create a keypair under umask 022 and `stat` the
  private key, then sign a rendered report with `dfs report` and confirm the written
  signature's suffix and first byte.
- [ ] Task: Run `ruff check`, `ruff format --check` and `ty check`.
- [ ] Task: Conductor - User Manual Verification 'The signing key is not for everyone'
  (Protocol in workflow.md)

## Risks

- Changing the suffix breaks any external script that greps for `*.asc`; the changelog
  entry is the warning, and the report is still verifiable with the public key.
- Windows has no POSIX mode bits. `chmod` there only toggles the read-only flag, so the
  test asserts the mode argument (true on every platform) and gates the `stat` assertion
  on `os.name == "posix"` rather than skipping the whole test.
- Moving `_write_private_key` touches the snapshot's key path, which decrypts evidence
  archives. Phase 2 re-runs the snapshot tests before any other change lands on top.
