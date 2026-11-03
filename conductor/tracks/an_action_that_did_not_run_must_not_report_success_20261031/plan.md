# Implementation Plan: An action that did not run must not report success

**Track:** an_action_that_did_not_run_must_not_report_success_20261031
**Source finding:** F-12 and F-13 in SCAN_REPORT_Dfs_20261031.md

## Phase 1: Red tests, one per site

- [x] Task: GATT — a test that makes `bleak` unimportable and asserts `connect` and
  `discover_services` report failure with the missing dependency named and no services.
  It must fail with `success=True`. —
  `test_bluetooth_gatt_paths.py::test_missing_bleak_is_a_named_failure_not_a_connection`;
  failed with `success=True` and two simulated services before the change.
- [x] Task: MITM — a test whose `iptables` invocation exits non-zero and asserts
  `start()` reports failure with the command error. It must fail with `RUNNING`. —
  `test_wifi_hotspot.py::test_start_fails_when_iptables_cannot_redirect` and
  `::test_configure_iptables_reports_a_non_zero_exit`; failed with `RUNNING` before.
- [x] Task: Deauth — a test whose sender returns `False` and asserts the result does not
  say a deauth was sent. It must fail. —
  `test_wifi_handshake_paths.py::test_deauth_capture_success_and_no_handshake`; failed
  on the "not captured after deauth" wording before.
- [x] Task: USB backup — a test where `adb` exits 0 and writes nothing, asserting
  `success=False` and the "exited 0 but wrote nothing" sentence. It must fail. —
  `test_usb_backup_content_paths.py::test_create_backup_that_writes_nothing_is_not_a_backup`;
  failed with `success=True` before.
- [x] Task: APK — a manifest without either attribute on a vulnerable `targetSdk`,
  asserting the two findings carry `"defaulted": true`. It must fail with no findings. —
  `tests/unit/test_apk_manifest_defaults.py`; failed with neither finding before.

## Phase 2: Report what was observed

- [x] Task: GATT — replace the simulated success with a failure naming the missing
  optional dependency; keep `_get_simulated_services` only behind an explicit caller
  opt-in, if one is ever wanted. — No caller wanted it: the method and the simulated
  table are gone, so no path can report a device that is not connected.
- [x] Task: MITM — have `_configure_iptables` and `_enable_ip_forwarding` return the
  observed outcome (checking `returncode`, not only exceptions) and propagate both into
  `start()`, failing with the command's stderr before `RUNNING` is set. —
  `_configure_iptables` now returns `(ok, error)` and checks both commands' exit status
  and stderr; `_enable_ip_forwarding` already returned a bool and is now read.
- [x] Task: Deauth — use `deauth_sent = self._send_deauth(...)` and set a named deauth
  failure when it is false, instead of letting the timeout wording stand for it. — The
  answer is kept as `metadata["deauth_sent"]` and the failure names the unsent
  deauthentication.
- [x] Task: USB backup — require the output path to exist and be non-empty after adb
  exits 0, and fail with that sentence when it is not.
- [x] Task: APK — resolve `allowBackup` and `usesCleartextTraffic` from `target_sdk` when
  the attribute is absent, emit the finding, and mark it `"defaulted": true`. — Also
  records the resolved `target_sdk` on the cleartext finding, and claims nothing when
  the manifest did not parse or the `targetSdk` is unknown.

## Phase 3: Verify

- [x] Task: Run the covering tests:
  `./.venv/Scripts/python.exe -m pytest tests/unit/test_bluetooth_gatt_paths.py tests/unit/test_wifi_handshake_paths.py tests/modules/exploitation/test_wifi_hotspot.py tests/unit/test_usb_backup_content_paths.py tests/unit/test_apk_manifest_defaults.py tests/modules/exploitation/test_bluetooth.py tests/modules/exploitation/test_usb_backup.py tests/unit/test_apk_permissions_vuln.py tests/unit/test_wifi_mitm_rogue_paths.py tests/unit/test_exploit_cli_wrappers.py -q`
  → 0 (the APK test file this plan originally named never existed; the list above
  replaces it).
- [x] Task: Exercise the user-facing path for the APK half: run the static analysis on a
  fixture APK with no `allowBackup` attribute and read the finding out of the JSON the
  CLI writes. — No APK fixture exists on this host, so the manifest-parse boundary was
  replaced with the dict it produces; `dfs apk analyze --output` wrote both findings,
  each with `"defaulted": true`.
- [x] Task: Run `ruff check`, `ruff format --check` and `ty check`.
- [ ] Task: Conductor - User Manual Verification 'Actions report what they observed' (Protocol in workflow.md)

## Risks

- The GATT failure path is the one a Linux host without `bleak` takes today, so an
  unguarded change turns a silent simulation into a visible error for anyone who was
  relying on it. That is the point of the track, but the changelog must say it.
- MITM's iptables helpers are also called from `stop()`; a return-value change must not
  make teardown fail when the rule was never installed.
- The APK default depends on `target_sdk`, which may itself be absent; the finding must
  be reported as defaulted rather than assumed when the sdk is unknown.
