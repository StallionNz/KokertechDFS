# Feature Specification: An action that did not run must not report success

## Overview

Four exploitation paths report an outcome they did not observe, and one analysis omits
the finding that the platform's own default produces.

- `dfs/modules/exploitation/bluetooth/gatt.py:199` returns `success=True` with
  `metadata={"simulated": True}` when `bleak` is missing, and `:309` fills
  `self._services` from `_get_simulated_services()`. A host without the dependency
  therefore reports a connected BLE device with a service table that belongs to no
  device — while `gatt.py`'s read and write branches were already fixed to refuse
  exactly this.
- `dfs/modules/exploitation/hotspot/mitm.py:127` and `:130` call
  `self._enable_ip_forwarding()` and `self._configure_iptables(config)` and discard both
  results, then report the MITM as `RUNNING` with `success=True`. The iptables helper
  returns success unless an exception is raised, so a non-zero exit from a
  permission-denied `iptables` reads as configured, and the run forwards nothing.
- `dfs/modules/exploitation/wifi/handshake.py:341-342` calls `self._send_deauth(...)`,
  discards its boolean, and sets `deauth_sent = True` unconditionally. A missing or
  failing `aireplay-ng` is then reported as "handshake not captured after deauth", which
  sends the operator to debug the wrong half of the capture.
- `dfs/modules/exploitation/usb/backup.py:226` returns `success=True, backup_file=<path>`
  whenever adb exits 0 and never stats the file. `adb backup` exits 0 when the user
  declines the on-device confirmation, so a file that does not exist is recorded as
  created at a named path.
- `dfs/modules/apk/static_analysis.py:54` and `:64` emit a finding only for an explicitly
  declared `usesCleartextTraffic` or `allowBackup`, while
  `dfs/modules/apk/decompile.py:98-99` sets both to `None` when the manifest attribute is
  absent. `android:allowBackup` defaults to true, and cleartext defaults to true below
  `targetSdk 28`, so the default, vulnerable configuration is the one that produces no
  finding.

## Goals

- Each of the four actions reports the outcome it observed: a failure with a named error
  when a prerequisite is missing or a step failed, and the real state otherwise.
- The APK analysis resolves the platform default instead of treating an absent attribute
  as false.

## Scope

**In:** the four exploitation call sites named above and the APK manifest findings
function, plus the result fields they populate.

**Out:** the dry-run branches (the WPS dry run already reports nothing from a
simulation), and any change to the authorisation gate.

## Acceptance criteria

- [x] A GATT connect/discover with `bleak` unimportable reports `success=False` and a
  named missing-dependency error, and returns no simulated service table. —
  `test_missing_bleak_is_a_named_failure_not_a_connection` (2026-11-04);
  `_get_simulated_services` was removed rather than left reachable.
- [x] A MITM start whose `iptables` invocation exits non-zero reports `success=False`
  with the command's error rather than `RUNNING`. —
  `test_start_fails_when_iptables_cannot_redirect`,
  `test_configure_iptables_reports_a_non_zero_exit` (2026-11-04).
- [x] A deauthentication whose sender returns false is not described as sent, and the
  result names the deauth failure rather than a capture timeout. —
  `test_deauth_capture_success_and_no_handshake` asserts
  `metadata["deauth_sent"] is False` and the named deauth failure (2026-11-04).
- [x] An `adb backup` that exits 0 without writing the destination reports `success=False`
  and says adb exited 0 but wrote nothing. —
  `test_create_backup_that_writes_nothing_is_not_a_backup`, covering a missing file and an
  empty one (2026-11-04).
- [x] An APK manifest with no `allowBackup`/usesCleartextTraffic attribute on a vulnerable
  `targetSdk` produces the finding with `"defaulted": true` in its details. —
  `tests/unit/test_apk_manifest_defaults.py`, five cases including the two negative ones
  (2026-11-04).
- [x] Each acceptance test fails against the tree as it stands today. — Recorded in the
  plan: every new case was run against the unmodified tree first and failed for the
  stated reason (2026-11-04).
