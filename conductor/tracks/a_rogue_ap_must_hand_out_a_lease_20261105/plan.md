# Implementation Plan: A rogue AP must hand out a lease

**Track:** a_rogue_ap_must_hand_out_a_lease_20261105
**Source finding:** F-11 in SCAN_REPORT_Dfs_20261105.md

## Phase 1: Red tests — the range and the discarded result

- [ ] Task: Write a test that patches `subprocess.Popen` and inspects the argument list
  `_start_dnsmasq` builds, asserting the `--dhcp-range=` value's two addresses parse with
  `ipaddress.IPv4Address` and start < end. It must fail on `192.0.2.1100`.
- [ ] Task: Write a test whose dnsmasq stub polls as exited with `bad dhcp-range` on
  stderr and asserts `deploy()` returns `success is False`, `state is
  RogueAPState.FAILED`, and an error naming dnsmasq. It must fail with `success=True` and
  `RUNNING`.

## Phase 2: Start dnsmasq the way hostapd is started

- [ ] Task: Replace the literal at `dfs/modules/exploitation/wifi/rogue_ap.py:296` with a
  module constant for the pool, validated before `Popen` so a future typo fails with a
  named error instead of a discarded one. Record in the constant's docstring that the end
  address was `192.0.2.1100`, which is not an address.
- [ ] Task: Make `_start_dnsmasq` (`:280-303`) poll after a short wait, mirroring
  `_start_hostapd` (`:247-274`), and return `False` with the process's stderr when it has
  exited. Keep the `OSError` path returning `False`, because a host without dnsmasq is the
  common case.
- [ ] Task: Re-run `test_rogue_ap_start_and_dnsmasq_failures` before continuing; it pins
  the `OSError` path and must stay green.

## Phase 3: Deploy only what started

- [ ] Task: Read the result at `:145`. On failure, terminate hostapd, set
  `state=RogueAPState.FAILED`, `success=False` and an error naming dnsmasq, and return
  before the duration sleep.
- [ ] Task: Move `state=RogueAPState.RUNNING` (`:152`) to after both processes have passed
  their check, so the state is set once and is true when it is set.
- [ ] Task: Check the CLI wrapper and the TUI result message for a branch that prints
  `RUNNING` from `state` alone, and name the file and line here when it changes.

## Phase 4: Verify

- [ ] Task: Run `./.venv/Scripts/python.exe -m pytest
  tests/unit/test_wifi_mitm_rogue_paths.py tests/modules/exploitation/test_wifi_hotspot.py
  tests/unit/test_exploit_cli_wrappers.py tests/unit/test_tui_callback_action_matrix.py -q`.
- [ ] Task: Exercise the user-facing path on a host with dnsmasq absent or denied: run the
  rogue-AP deployment and confirm the message names dnsmasq rather than reporting
  `RUNNING`.
- [ ] Task: Run `ruff check`, `ruff format --check` and `ty check`.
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
