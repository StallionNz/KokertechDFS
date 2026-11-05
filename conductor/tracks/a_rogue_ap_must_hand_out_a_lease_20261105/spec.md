# Feature Specification: A rogue AP must hand out a lease

## Overview

`RogueAP.deploy` starts hostapd, checks it, then starts dnsmasq for DHCP and discards the
answer: `self._start_dnsmasq(config)` at
`dfs/modules/exploitation/wifi/rogue_ap.py:145` returns a value nothing reads. Two
defects hide behind that discard.

- The range it hands dnsmasq is `--dhcp-range=192.0.2.110,192.0.2.1100,12h` (`:296`).
  `1100` is not an IPv4 octet, so dnsmasq refuses the range and exits — the AP hands out
  no lease at all.
- `_start_dnsmasq` (`:280-303`) returns `True` the moment `Popen` succeeds and never
  polls, so even a dnsmasq that has already died reads as started. `_start_hostapd`
  (`:247-274`) does the opposite: it waits, polls, and names `"hostapd exited immediately"`.

`deploy` then sets `state=RogueAPState.RUNNING` before dnsmasq is started (`:152`) and
`result.success = True` after the run (`:154`). The deployment therefore reports a running
access point with no DHCP service, and an operator sees a client that never associates and
a handshake that never arrives as a property of the target rather than of this typo.

This is finding F-11 in `SCAN_REPORT_Dfs_20261105.md`.

## Goals

- The range dnsmasq receives is a valid pool, and an invalid one fails before anything is
  spawned.
- A dnsmasq that did not start fails the deployment with a named error.
- `state=RUNNING` and `success=True` are reported only when both processes are up.

## Scope

**In:** `deploy` and `_start_dnsmasq` in `dfs/modules/exploitation/wifi/rogue_ap.py`, and
the rogue-AP tests in `tests/unit/test_wifi_mitm_rogue_paths.py`.

**Out:** the dry-run branch (`:118-126`), which reports `RUNNING` from a simulation — a
claim of the same family but not a lease, recorded as a limitation below; `stop()`; the
hotspot/MITM module.

## Requirements

- **R1 (F-11a):** the DHCP pool is a named constant, validated with
  `ipaddress.IPv4Address` on both ends and `start <= end` before `Popen`. The end address
  becomes `192.0.2.200` — the pool that begins at `.110` inside the documentation block
  `192.0.2.0/24` — and the constant's docstring says the old value was not an address.
- **R2 (F-11b):** `_start_dnsmasq` polls like `_start_hostapd` does: a short wait, then
  `poll()`. A process that exited returns `False` and carries the reason from its stderr.
- **R3 (F-11c):** `deploy` reads the result. On failure it stops hostapd, sets
  `state=FAILED`, `success=False` and an `error` naming dnsmasq; it sets
  `state=RUNNING` only after both processes passed their check.

## Acceptance criteria

- [x] A test that captures the argv `_start_dnsmasq` builds asserts the `--dhcp-range=`
  argument's two addresses are accepted by `ipaddress.IPv4Address` with start < end. It
  fails today on `192.0.2.1100`. —
  `test_rogue_ap_hands_dnsmasq_a_valid_pool` (2026-11-05).
- [x] A dnsmasq stub whose `poll()` returns `1` and whose `stderr` reads `bad dhcp-range`
  makes `deploy()` return `success is False`, `state is RogueAPState.FAILED`, and an error
  containing `dnsmasq`. It fails today with `success=True, RUNNING`. —
  `test_a_dnsmasq_that_exits_fails_the_deployment` (2026-11-05); it failed with
  `success=True, RUNNING`, and again with `success=True, FAILED` after the first
  implementation, because the reused hostapd result carried its own `success`.
- [x] The healthy pair still deploys: `test_rogue_ap_deploys_and_stops_processes` stays
  green, and a process whose `poll()` is `None` counts as running. — Green after the change.
- [x] On the failure path the hostapd process is terminated, so a failed deployment leaves
  no access point listening without DHCP. — `_stop_hostapd()`, asserted by the same test.
- [x] A pool that does not parse fails before `Popen`
  (`test_an_invalid_pool_fails_before_dnsmasq_is_started`), so R1's validation is the thing
  pinned rather than assumed.
- [x] `./.venv/Scripts/python.exe -m pytest tests/unit/test_wifi_mitm_rogue_paths.py
  tests/modules/exploitation/test_wifi_hotspot.py tests/unit/test_exploit_cli_wrappers.py
  -q` is green. — 109 passed across the five files run with
  `test_exploit_scope_case.py` and `test_exploit_outputs_reach_the_case.py`, exit 0.
- [x] `CHANGELOG.md` `## [Unreleased]` records that a rogue AP whose DHCP cannot start now
  reports failure instead of `RUNNING`. — Under `### Fixed` (2026-11-05).

## Limitations recorded

- The dry-run branch at `:118-126` still returns `state=RUNNING` with
  `metadata={"dry_run": True}`. That is a simulation claiming an operational state, which
  is the rule `a_simulation_establishes_no_access_20261105` argues for its own package; it
  is left here deliberately so this track's acceptance stays about the lease.
- A poll window is a check, not a guarantee: a dnsmasq that dies after the window still
  leaves a deployment reported as running. Supervision belongs to a later track.
