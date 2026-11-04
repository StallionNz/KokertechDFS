# Implementation Plan: A simulation establishes no access

**Track:** a_simulation_establishes_no_access_20261105
**Source finding:** F-10 in SCAN_REPORT_Dfs_20261105.md

## Phase 1: Red tests — the claim on both branches

- [ ] Task: In `tests/unit/test_bluetooth_exploit_registry_paths.py`, extend
  `test_registered_wrappers_support_safe_dry_run` to assert `access_level is
  AccessLevel.NONE`, `shell_access is False` and `root_access is False` for all three
  CVEs. It must fail for BlueBorne with `SHELL` and for KNOB/Blurtooth with `NETWORK`.
- [ ] Task: Rewrite `test_blueborne_wrapper_maps_vulnerability_result` to assert
  `access_level is AccessLevel.NONE`, `shell_access is False` and `success is False` for
  a `vulnerable=True` implementation, keeping `metadata["vulnerable"] is True` and the
  evidence assertion. It must fail on `shell_access is True` today. State in the
  docstring why the assertion moved: a detection is a finding, not a shell.
- [ ] Task: Add the not-vulnerable case, asserting `metadata["vulnerable"] is False`, so
  "found it" and "did not find it" stay distinguishable once `success` is false for both.

## Phase 2: Report no access

- [ ] Task: Set `access_level=AccessLevel.NONE`, `shell_access=False` and
  `root_access=False` in the dry-run branch of `BlueBorneExploit` (`:130-141`), `KNOBExploit`
  (`:204-212`) and `BlurtoothExploitWrapper` (`:275-283`), following the comment and shape
  already in `dfs/modules/exploitation/usb/lock_bypass.py:127-138`.
- [ ] Task: Change the live branches (`:153-155`, `:224-225`, `:295-296`) to
  `success=False` and `access_level=AccessLevel.NONE`, keeping `metadata["vulnerable"]`
  as the finding.
- [ ] Task: Sweep the rest of `dfs/modules/exploitation/` for the same mapping — a
  detection assigned to an `access_level` — and either fix it here or record it in the
  plan as belonging to another vector.

## Phase 3: The CLI says what happened

- [ ] Task: Read `dfs_headless_cli/exploit/bluetooth.py` for how it renders `success`,
  `access_level` and a dry run, and make a vulnerable-but-no-access result print that
  sentence instead of a bare failure. Name the branch and line in this plan when it changes.
- [ ] Task: Confirm the case record for the run keeps `vulnerable` in its metadata, and
  that a refusal or a detection still reaches the authorisation trail as the landed
  `exploit_effects_must_reach_the_case_record` track requires.

## Phase 4: Verify

- [ ] Task: Run `./.venv/Scripts/python.exe -m pytest
  tests/unit/test_bluetooth_exploit_registry_paths.py
  tests/modules/exploitation/test_bluetooth.py tests/unit/test_exploit_cli_wrappers.py
  tests/unit/test_tui_callback_action_matrix.py -q`.
- [ ] Task: Exercise the user-facing path: run the Bluetooth check against a lab target
  or a stub, once with `--dry-run` and once live, and read `access_level`, `success` and
  the message out of the JSON the CLI writes.
- [ ] Task: Run `ruff check`, `ruff format --check` and `ty check`.
- [ ] Task: Conductor - User Manual Verification 'A simulation establishes no access'
  (Protocol in workflow.md)

## Risks

- `success` is read by the CLI wrappers, the TUI result view and the case record. A
  detection turning false is correct under this track's rule but changes what a scripted
  exit status means, which is why R3 requires the message to carry the finding.
- The TUI's result rendering may colour a row from `success`; a vulnerable-but-no-access
  row must not read as "nothing happened".
- The three wrappers share a pattern but not code. Fixing one and copying the shape to
  the others is acceptable here; a shared helper would be a refactor this track does not
  need.
