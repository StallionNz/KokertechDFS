# Implementation Plan: A rogue AP must hand out a lease

**Track:** a_rogue_ap_must_hand_out_a_lease_20261105
**Source finding:** F-11 in SCAN_REPORT_Dfs_20261105.md

## Phase 1: Red tests — the range and the discarded result

- [x] Task: Write a test that patches `subprocess.Popen` and inspects the argument list
  `_start_dnsmasq` builds, asserting the `--dhcp-range=` value's two addresses parse with
  `ipaddress.IPv4Address` and start < end. It must fail on `192.0.2.1100`. —
  `test_rogue_ap_hands_dnsmasq_a_valid_pool`, which also pins the end address inside
  `192.0.2.0/24` and the lease time; failed on `192.0.2.1100` before the change.
- [x] Task: Write a test whose dnsmasq stub polls as exited with `bad dhcp-range` on
  stderr and asserts `deploy()` returns `success is False`, `state is
  RogueAPState.FAILED`, and an error naming dnsmasq. It must fail with `success=True` and
  `RUNNING`. — `test_a_dnsmasq_that_exits_fails_the_deployment`; failed with
  `success=True, RUNNING` before the change. It also asserts hostapd was terminated.
- [x] Task: Add the control the plan's R1 implies but did not list: a pool that does not
  parse fails before `Popen` (`.scratch`-free, `test_an_invalid_pool_fails_before_
  dnsmasq_is_started`), so the validation is pinned rather than assumed.

## Phase 2: Start dnsmasq the way hostapd is started

- [x] Task: Replace the literal at `dfs/modules/exploitation/wifi/rogue_ap.py:296` with a
  module constant for the pool, validated before `Popen` so a future typo fails with a
  named error instead of a discarded one. Record in the constant's docstring that the end
  address was `192.0.2.1100`, which is not an address. — `DHCP_POOL`,
  `DHCP_LEASE_TIME` and `dhcp_range_argument()`, which raises `ValueError` for a pool
  that does not parse or does not ascend.
- [x] Task: Make `_start_dnsmasq` (`:280-303`) poll after a short wait, mirroring
  `_start_hostapd` (`:247-274`), and return `False` with the process's stderr when it has
  exited. Keep the `OSError` path returning `False`, because a host without dnsmasq is the
  common case. — The wait is now `START_SETTLE_S`, shared with `_start_hostapd` so the two
  checks cannot drift. The signature stays `-> bool` because a test pins `is False`, so the
  reason travels in `self._dnsmasq_error`; `_read_process_stderr` decodes the pipe and
  reports nothing for anything that is not text or bytes, so a stub cannot leak its
  `repr` into an examiner-facing error.
- [x] Task: Re-run `test_rogue_ap_start_and_dnsmasq_failures` before continuing; it pins
  the `OSError` path and must stay green. — Green, and its `is False` assertion is what
  decided the `-> bool` shape above.

## Phase 3: Deploy only what started

- [x] Task: Read the result at `:145`. On failure, terminate hostapd, set
  `state=RogueAPState.FAILED`, `success=False` and an error naming dnsmasq, and return
  before the duration sleep. — The first attempt set state and error but not `success`,
  because `result` is the *hostapd* result and its flag was already `True`; the new test
  caught it (`success=True` beside `state=FAILED`) and the branch now clears it, with a
  comment saying why. The terminate is `_stop_hostapd()` (extracted from `stop()`, which
  now calls it and `_stop_dnsmasq()`), so a failed deployment leaves no AP listening.
- [x] Task: Move `state=RogueAPState.RUNNING` (`:152`) to after both processes have passed
  their check, so the state is set once and is true when it is set. — Set immediately
  after the dnsmasq check, before the run-duration sleep.
- [x] Task: Check the CLI wrapper and the TUI result message for a branch that prints
  `RUNNING` from `state` alone, and name the file and line here when it changes. — None
  found, so nothing changed. `dfs_headless_cli/exploit/wifi.py:433-437` branches on
  `result.success` and prints `result.error`, so a failed deployment already names dnsmasq
  there; the file has no `state` branch. There is no rogue-AP action in
  `dfs_headless_cli/_tui_callback_exploit.py` or the Rust catalog (the TUI reaches Wi-Fi
  through `exploit wifi …` only), so no result view reads `RogueAPState`.

## Phase 4: Verify

- [x] Task: Run `./.venv/Scripts/python.exe -m pytest
  tests/unit/test_wifi_mitm_rogue_paths.py tests/modules/exploitation/test_wifi_hotspot.py
  tests/unit/test_exploit_cli_wrappers.py tests/unit/test_tui_callback_action_matrix.py -q`.
  — 109 passed across the five files run, exit 0 (`test_exploit_scope_case.py` and
  `test_exploit_outputs_reach_the_case.py` were added because they drive the same command).
- [x] Task: Exercise the user-facing path on a host with dnsmasq absent or denied: run the
  rogue-AP deployment and confirm the message names dnsmasq rather than reporting
  `RUNNING`. — `.scratch/rogue-ap-check.py` ran the real `deploy` with a live hostapd
  stand-in and `Popen` raising `FileNotFoundError` for dnsmasq: `success=False`,
  `state=failed`, `error="dnsmasq could not start: [Errno 2] … 'dnsmasq'"`, hostapd
  terminated, and the CLI's message
  `Rogue AP deployment failed: dnsmasq could not start: …`. This host has no dnsmasq, so
  the deployment cannot be run for real here.
- [x] Task: Run `ruff check`, `ruff format --check` and `ty check`. — All exit 0.
- [ ] Task: Conductor - User Manual Verification 'A rogue AP must hand out a lease'
  (Protocol in workflow.md)

## Risks

- `_start_dnsmasq` gains a wait, and `deploy` is called from a CLI command and a TUI
  action. The wait must be the same short poll hostapd uses, not a new blocking sleep in
  the caller's thread.
- The failure path now terminates hostapd. If the terminate itself fails, the original
  dnsmasq error must still be the one reported, not the cleanup error.
- `test_rogue_ap_deploys_and_stops_processes` patches `Popen` with two running processes;
  the poll check must treat `poll() is None` as running or that regression test breaks
  for the wrong reason.
