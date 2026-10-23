# Feature Specification: Passkey pull cleanup leaves device copies

## Overview

`pull_passkey_artifacts` copies each credential store from `/data/…` to
`/sdcard/dfs-<name>`, pulls it, and then removes the copy. The removal is a shell call inside the
same `try` block as the pull (`dfs/modules/credentials/fido2.py:113`): when `devices.pull` raises,
control jumps to the `except` at `dfs/modules/credentials/fido2.py:115` and the `rm -f` never runs.

The result is that a forensic tool leaves a copy of the examined device's passkey store — a
`Web Data` or fido credential database — on that device's `/sdcard`, which on most Android builds is
readable by any app holding a storage permission. The case records only "pull failed"
(`passkey_pull` acquisition entry), so nothing in the bundle says a copy may remain.

## Goals

- A copy made for pulling is removed on every exit from the pull, including a raising `adb pull`.
- A removal that itself fails is recorded on the artifact, not only logged, so a bundle can state
  that a copy may remain on the device.
- The behaviour is pinned by tests that fail against the current code.

## Scope

**In:** the `finally` around the pull, the cleanup-failure record, and the two tests.

**Out:** the `sh_quote` double-quote gap (`dfs/modules/credentials/_passkey_exports.py:26`); the
`maxdepth 5` discovery depth and the 200-artifact cap (`dfs/modules/credentials/fido2.py:72`,
`dfs/modules/credentials/fido2.py:93`); the extraction/parse step after the pull; any change to the
`PasskeyArtifact` fields beyond the cleanup record.

## Acceptance Criteria

- [ ] A test where `devices.pull` raises still observes a `devices.shell` call carrying `rm -f` for
      the same remote temp path, and the artifact is reported with the pull failure it already
      reported.
- [ ] A test where the `rm -f` shell call raises records a `passkey_cleanup_failed` entry in the
      artifact's `acquisition_errors`, naming the remote path.
- [ ] A successful pull + cleanup path is unchanged: one `cp`, one `pull`, one `rm`, and no
      cleanup error on the artifact.
- [ ] `PasskeyArtifact.status` for the raising-pull case still reflects the pull failure, not the
      cleanup outcome.
- [ ] No credential material is written anywhere except `output_dir` and the device temp path that
      is now removed on every path.

## Verification

```
python -m pytest tests/unit -k "passkey or fido2"
python -m pytest tests/modules -k passkey
```
