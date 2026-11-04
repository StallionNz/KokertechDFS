# Feature Specification: A simulation establishes no access

## Overview

The three Bluetooth PoC wrappers in
`dfs/modules/exploitation/bluetooth/exploits/__init__.py` report access they never had,
on both of their branches.

- A dry run — the lab mode that touches no device — returns `success=True` with
  `access_level=AccessLevel.SHELL` and `shell_access=True` for BlueBorne (`:130-141`,
  the claim is `:136-137`), `AccessLevel.NETWORK` for KNOB (`:204-212`, claim at `:208`)
  and `AccessLevel.NETWORK` for Blurtooth (`:275-283`, claim at `:279`).
- A live run that only *detected* an unpatched target maps that detection to access:
  `access_level=AccessLevel.SHELL if result.vulnerable else AccessLevel.NONE` and
  `shell_access=result.vulnerable` (`:154-155`), `AccessLevel.NETWORK` (`:225`, `:296`).

Any consumer that reads `access_level`, `shell_access` or `success` without also reading
`metadata["dry_run"]` therefore gets a compromise claim from a simulation, and a second
one from a check that gained nothing. The package already decided against this once:
`dfs/modules/exploitation/usb/lock_bypass.py:127-138` returns `AccessLevel.NONE` from a
dry run with a comment saying a simulation establishes no access, and
`dfs/modules/exploitation/wifi/wps.py:81-95` returns a labelled simulation that recovered
no PIN. Bluetooth is now the exception, so the package contradicts itself.

This is finding F-10 in `SCAN_REPORT_Dfs_20261105.md`. The report's evidence named
BlueBorne; this spec extends the same rule to all three wrappers, because a track that
fixes one leaves two sites making the identical claim.

## Goals

- A dry run reports the access it observed: none.
- A live detection is reported as a finding (`vulnerable`), not as access.
- `success`, `access_level`, `shell_access` and `root_access` agree with each other for
  every Bluetooth result.

## Scope

**In:** the dry-run and live-detection branches of `BlueBorneExploit`, `KNOBExploit` and
`BlurtoothExploitWrapper` in `dfs/modules/exploitation/bluetooth/exploits/__init__.py`,
the assertions that pin them in `tests/unit/test_bluetooth_exploit_registry_paths.py`,
and the CLI wrapper's rendering of a vulnerable-but-no-access result.

**Out:** the `BluetoothExploitImpl` classes' own `check_vulnerable` results (they report a
vulnerability check, not an `ExploitResult`); the other vectors' live paths; the
authorisation gate.

## Requirements

- **R1 (F-10a):** every dry-run branch returns `access_level=AccessLevel.NONE`,
  `shell_access=False`, `root_access=False`, keeping `success=True` and
  `metadata["dry_run"] is True` — the check ran, and it claims nothing beyond that.
- **R2 (F-10b):** a live run whose check found the target vulnerable returns
  `access_level=AccessLevel.NONE`, `shell_access=False` and `success=False`, with
  `metadata["vulnerable"] is True` carrying the finding. `success=True` is reserved for a
  run that observed the access it reports.
- **R3:** the CLI surface names the finding. Where `success` is false but
  `metadata["vulnerable"]` is true, the command's message says the target is vulnerable
  and that no access was obtained, so a non-zero or zero status is not the only signal.

## Acceptance criteria

- [x] For all three CVEs, `get_exploit(cve).execute(TARGET, dry_run=True)` returns
  `access_level is AccessLevel.NONE`, `shell_access is False`, `root_access is False`,
  `success is True` and `metadata["dry_run"] is True`. Pinned by
  `test_registered_wrappers_support_safe_dry_run`, which failed for BlueBorne (`SHELL`)
  and both others (`NETWORK`) before the fix.
- [x] A live BlueBorne wrapper whose implementation reports `vulnerable=True` returns
  `access_level is AccessLevel.NONE`, `shell_access is False` and `success is False`,
  with `metadata["vulnerable"] is True`. Pinned by
  `test_blueborne_wrapper_maps_vulnerability_result`, which failed on
  `shell_access is True` before the fix.
- [x] The same assertions hold for KNOB and Blurtooth through a stubbed
  `check_vulnerable` (`test_knob_and_blurtooth_wrappers_map_results`).
- [x] A wrapper whose implementation reports `vulnerable=False` still reports
  `success is False`, `access_level is AccessLevel.NONE` and `metadata["vulnerable"] is
  False`, so the two outcomes stay distinguishable
  (`test_blueborne_wrapper_reports_a_target_that_was_not_vulnerable`).
- [x] `./.venv/Scripts/python.exe -m pytest tests/unit/test_bluetooth_exploit_registry_paths.py
  tests/modules/exploitation/test_bluetooth.py -q` is green — 126 passed across the
  four files the plan names — with `test_blueborne_wrapper_maps_vulnerability_result`'s
  `shell_access` assertion changed in the same commit and the reason stated in its
  docstring: a detection is not a shell.
- [x] `CHANGELOG.md` `## [Unreleased]` records that a dry run and a detection no longer
  report access, because every consumer of `success` sees a different value, and names
  the zero-click dry run fixed by the same sweep.

## Decision recorded

`success` means "the run observed an outcome", and a detection is an observed outcome —
but not the one `success` has been used to mean in this package, where it gates messages
and exit statuses as "the exploit worked". Reporting `success=True` beside
`access_level=NONE` would recreate the contradiction F-10 is about, so R2 sets
`success=False` and keeps the finding in `metadata["vulnerable"]`, with R3 requiring the
CLI to say so in words.

The sweep required by the plan (a detection assigned to an `access_level`) found one
more site in another vector: the zero-click dry run
(`dfs/modules/exploitation/zeroclick/exploits/cve_2025_48593.py:338`) reported
`access_level="shell"`, and the outer `ExploitResult` copied it. That is the same
simulation-establishing-access claim, so it was fixed here rather than deferred — the
`Out` clause above excludes other vectors' *live* paths, not a dry run making the claim
this track exists to remove.
