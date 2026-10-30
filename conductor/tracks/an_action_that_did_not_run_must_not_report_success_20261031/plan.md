# Implementation Plan: An action that did not run must not report success

**Track:** an_action_that_did_not_run_must_not_report_success_20261031
**Source finding:** F-12 and F-13 in SCAN_REPORT_Dfs_20261031.md

## Phase 1: Red tests, one per site

- [ ] Task: GATT — a test that makes `bleak` unimportable and asserts `connect` and
  `discover_services` report failure with the missing dependency named and no services.
  It must fail with `success=True`.
- [ ] Task: MITM — a test whose `iptables` invocation exits non-zero and asserts
  `start()` reports failure with the command error. It must fail with `RUNNING`.
- [ ] Task: Deauth — a test whose sender returns `False` and asserts the result does not
  say a deauth was sent. It must fail.
- [ ] Task: USB backup — a test where `adb` exits 0 and writes nothing, asserting
  `success=False` and the "exited 0 but wrote nothing" sentence. It must fail.
- [ ] Task: APK — a manifest without either attribute on a vulnerable `targetSdk`,
  asserting the two findings carry `"defaulted": true`. It must fail with no findings.

## Phase 2: Report what was observed

- [ ] Task: GATT — replace the simulated success with a failure naming the missing
  optional dependency; keep `_get_simulated_services` only behind an explicit caller
  opt-in, if one is ever wanted.
- [ ] Task: MITM — have `_configure_iptables` and `_enable_ip_forwarding` return the
  observed outcome (checking `returncode`, not only exceptions) and propagate both into
  `start()`, failing with the command's stderr before `RUNNING` is set.
- [ ] Task: Deauth — use `deauth_sent = self._send_deauth(...)` and set a named deauth
  failure when it is false, instead of letting the timeout wording stand for it.
- [ ] Task: USB backup — require the output path to exist and be non-empty after adb
  exits 0, and fail with that sentence when it is not.
- [ ] Task: APK — resolve `allowBackup` and `usesCleartextTraffic` from `target_sdk` when
  the attribute is absent, emit the finding, and mark it `"defaulted": true`.

## Phase 3: Verify

- [ ] Task: Run the covering tests:
  `./.venv/Scripts/python.exe -m pytest tests/unit/test_bluetooth_gatt_paths.py tests/unit/test_wifi_handshake_paths.py tests/modules/exploitation/test_wifi_hotspot.py tests/unit/test_usb_backup_content_paths.py tests/unit/test_apk_static_analysis.py -q`.
- [ ] Task: Exercise the user-facing path for the APK half: run the static analysis on a
  fixture APK with no `allowBackup` attribute and read the finding out of the JSON the
  CLI writes.
- [ ] Task: Run `ruff check`, `ruff format --check` and `ty check`.
- [ ] Task: Conductor - User Manual Verification 'Actions report what they observed' (Protocol in workflow.md)

## Risks

- The GATT failure path is the one a Linux host without `bleak` takes today, so an
  unguarded change turns a silent simulation into a visible error for anyone who was
  relying on it. That is the point of the track, but the changelog must say it.
- MITM's iptables helpers are also called from `stop()`; a return-value change must not
  make teardown fail when the rule was never installed.
- The APK default depends on `target_sdk`, which may itself be absent; the finding must
  be reported as defaulted rather than assumed when the sdk is unknown.
