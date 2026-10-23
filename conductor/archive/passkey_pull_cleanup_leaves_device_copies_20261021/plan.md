# Implementation Plan: Passkey pull cleanup leaves device copies

The defect and its evidence are in `spec.md`; the finding is F-1 of
`SCAN_REPORT_Dfs_20261021.md` §6.

## Phase 1: Cleanup in a finally

- [x] Task: Move the `su -c "rm -f …"` call out of the `try` at
      `dfs/modules/credentials/fido2.py:111` and into a `finally:` that wraps the `devices.pull`
      call, so it runs whether the pull returns or raises.
- [x] Task: Record a failed removal on the artifact instead of only calling `log.warning` — append
      a `passkey_cleanup_failed` entry (source: the remote path, operation: `remove device temp
      copy`) to the same `AcquisitionLog` the pull failure uses, so it survives into
      `acquisition_errors`.
- [x] Task: Add the failing-pull test (make `devices.pull` raise; assert the `rm -f` shell call
      still happened for that path) and the cleanup-failure test (make the `rm -f` shell call
      raise; assert the `passkey_cleanup_failed` entry), and re-run the existing passkey unit tests
      unchanged.
- [ ] Task: Conductor - User Manual Verification 'Phase 1: Cleanup in a finally' (Protocol in
      workflow.md)

## Verification record (2026-10-21)

Implementation: `dfs/modules/credentials/fido2.py`. The removal is a `finally` around `devices.pull`
through `_remove_device_staging_copy`, which records `remove device temp copy` on the artifact's
acquisition log; the artifact is built after the `finally`, so a cleanup failure raised by a failed
pull appears beside the pull failure instead of replacing it. The success path merges the stage log
and the parse log through `resolve_status`, so a cleanup failure cannot be reported as a clean read.
A staged copy that was never created (the `cp` itself raised) is not removed and is recorded as
`copy artifact to device temp path`.

Checks run on 2026-10-21, all green:

- `pytest tests/unit/test_credentials_fido2.py -q` → 7 passed (3 new).
- The two new tests fail against the previous `fido2.py` (restored from `HEAD` and re-run: 2 failed,
  exit 1), so they pin the defect rather than the implementation.
- `pytest tests/unit/test_case_management_integrations.py tests/unit/test_cli_more.py
  tests/unit/test_tui_callback_case_flows.py -q` → 20 passed.
- `ruff check`, `ruff format --check`, `ty check` → clean.

Deviation from the spec's wording: the recorded operation is `remove device temp copy`, which the
spec named as `passkey_cleanup_failed`. The acquisition entry's `operation` field carries that
string and the log subject is `passkey_pull`; there is no separate `passkey_cleanup_failed` entry
type, because reusing `AcquisitionLog` is what makes the failure reach `acquisition_errors` and the
report's partial-acquisition summary.

Manual verification still required (phase task 4): the change is proven against a fake device. On a
rooted device, unplug the USB cable during an `adb pull` after the copy has succeeded, then confirm
`su -c "ls /sdcard/dfs-*"` finds nothing and the artifact's `acquisition_errors` names
`remove device temp copy` only when the removal itself failed.

## Out of scope

`sh_quote`'s double-quote gap, the discovery depth, the 200-artifact cap, and the SQLite
extraction step are recorded in the spec's Scope section and are not part of this track.

## Closure record (2026-10-24) — archived

Re-checked against the live tree before archiving: `dfs/modules/credentials/fido2.py` removes the
device staging copy in a `finally` around `devices.pull`, and `_remove_device_staging_copy` records
`remove device temp copy` on the artifact's acquisition log instead of only logging a warning.
`pytest tests/unit/test_credentials_fido2.py` → 7 passed, exit 0.

The phase's manual checkpoint stays open, and it is the only open item: it asks for a rooted device
and a physical cable pull during `adb pull`, neither of which exists in this environment. The
pull-raises and cleanup-raises cases are pinned by the fake device in the suite, and the device-side
confirmation is recorded as an open limitation in `conductor/tracks.md`. The engineering work is
complete; that confirmation is what would close the checkpoint.
