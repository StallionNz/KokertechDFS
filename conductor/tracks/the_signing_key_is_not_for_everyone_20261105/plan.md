# Implementation Plan: The signing key is not for everyone

**Track:** the_signing_key_is_not_for_everyone_20261105
**Source finding:** F-4 in SCAN_REPORT_Dfs_20261105.md

## Phase 1: Red test — the key is created world-readable

- [x] Task: Write a test that records `os.open` while `generate_examiner_keypair` runs
  and asserts the private key's mode argument is `0o600` with `O_CREAT|O_WRONLY`, then
  asserts `stat.S_IMODE(...) & 0o077 == 0` under `os.name == "posix"`. It must fail with
  the default `0o666` and a `0644` key; mirror
  `tests/unit/test_forensics_snapshot.py:78-99`, which already pins the snapshot key the
  same way. — `tests/unit/test_report_signing.py::test_the_examiner_key_is_created_owner_only`;
  failed before the change with "the private key was written without os.open, so it
  carries no mode" (zero recorded calls), which is the defect stated plainly.
- [x] Task: Add the second control as a test: a private key left at `0644` by an earlier
  run is narrowed on the next call, because `O_TRUNC` alone keeps the old mode. —
  `::test_a_private_key_left_wider_is_narrowed`; its `stat` half runs only under
  `os.name == "posix"`, because Windows reports `0o666` for any writable file.

## Phase 2: Create the key narrow

- [x] Task: Move `_write_private_key` out of `dfs/modules/forensics/snapshot.py:46` into
  the shared core layer as `write_private_key`, and import it from both
  `snapshot.py` and `chain_of_custody.py` so the owner-only rule has one implementation.
  `test_forensics_snapshot.py` patches `snapshot_module.os.open`, which resolves to the
  `os` module itself, so the recording test keeps working after the move. — It now lives
  in `dfs/core/security.py:40`. The prediction about the patch was wrong in one detail:
  `snapshot.py` no longer imports `os`, so `snapshot_module.os` raised `AttributeError`;
  the test now patches `dfs.core.security.os.open`, the module that owns the writer.
- [x] Task: Use it in `generate_examiner_keypair` for the private key only; leave the
  public key's `write_bytes` as it is, because a public key is meant to be shared. —
  `chain_of_custody.py:180`.
- [x] Task: Re-run the snapshot and custody tests before continuing, so the extraction is
  proven to change no behaviour. — `test_forensics_snapshot.py` and
  `test_messaging_snapshot_network_malware.py` green after the move, before the armour
  change landed.

## Phase 3: Red test — `armor` does not describe the bytes

- [x] Task: Write a test that signs a report through `sign_report_file(..., armor=True,
  private_key_path=...)` and asserts the returned `"armor"` is `False`, the signature
  path ends in `.sig`, and the first byte is not `-`. It must fail today: the path is
  `.asc` and `"armor"` is `True` while the bytes are raw PSS. —
  `::test_a_private_key_signature_is_binary_and_says_so`; failed with
  `assert True is False` on `res["armor"]` before the change.
- [x] Task: Extend it to verify the written file with `verify_report_signature` and the
  matching public key, so the format change is proven still verifiable. — Included in the
  same test; `status == "verified"`.

## Phase 4: Make the flag true

- [x] Task: In the RSA branch of `sign_report_file`, write `.sig` and return
  `"armor": False`; keep `.asc` and `"armor": True` on the gpg branch, which produces a
  real OpenPGP signature. Record the decision in the docstring rather than leaving a
  parameter that silently does nothing. — `chain_of_custody.py:270-285`; the docstring
  says `armor` applies to the gpg branch.
- [x] Task: Check the two private-key call sites for a suffix dependency —
  `dfs_headless_cli/report.py:524-530` and `dfs_headless_cli/_tui_callback_report.py:338`
  — and update any message or manifest field that names `.asc`. — Neither depends on the
  suffix: `report.py:537-548` registers `signature["signature_path"]` whatever it is, and
  the TUI callback ignores the signature path. Two other places named `.asc` and both
  changed: `tests/unit/test_report_certification.py:137` (the file it asserts exists) and
  `docs/USER_MANUAL.md:1016-1021` (the documented suffix).
- [x] Task: Add the `CHANGELOG.md` `## [Unreleased]` entry naming the `.asc` → `.sig`
  change. — The entry also carries the key-mode half, because both are user-facing and
  the release note is where a script's assumption is broken.

## Phase 5: Verify

- [x] Task: Run `./.venv/Scripts/python.exe -m pytest tests/unit/test_report_signing.py
  tests/unit/test_chain_of_custody.py tests/unit/test_report_certification.py
  tests/unit/test_forensics_snapshot.py -q`. — 19 passed, exit 0. An adjacent run of
  `test_reporting_chain_and_runtime_phase4.py`, `test_report_cli.py`,
  `test_tui_callback_case_flows.py` and `test_messaging_snapshot_network_malware.py`
  passed 38 more, exit 0.
- [x] Task: Exercise the user-facing path: create a keypair under umask 022 and `stat` the
  private key, then sign a rendered report with `dfs report` and confirm the written
  signature's suffix and first byte. — Generated a keypair, signed a report and verified
  it: `status signed`, `armor False`, suffix `.sig`, first byte not `-`, and
  `verify_report_signature` returned `verified`. The CLI half is
  `test_report_certification.py::test_a_certification_can_be_signed_and_the_signature_verifies`,
  which invokes `report certify --sign --private-key` and is green. On this Windows host
  `stat` reports `0o666` for any writable file, so the mode is proven by the recorded
  `os.open` argument, not by `stat`; the POSIX `stat` assertion runs in CI.
- [x] Task: Run `ruff check`, `ruff format --check` and `ty check`. — All clean, exit 0.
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
