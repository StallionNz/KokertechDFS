# Implementation Plan: A simulation establishes no access

**Track:** a_simulation_establishes_no_access_20261105
**Source finding:** F-10 in SCAN_REPORT_Dfs_20261105.md

Phase 5 covers R4 — the result-view half of the finding — and was added on
2026-11-05 after the CLI work landed; the plan's own risk list had already named
it as open.

## Phase 1: Red tests — the claim on both branches

- [x] Task: In `tests/unit/test_bluetooth_exploit_registry_paths.py`, extend
  `test_registered_wrappers_support_safe_dry_run` to assert `access_level is
  AccessLevel.NONE`, `shell_access is False` and `root_access is False` for all three
  CVEs. It failed for BlueBorne with `SHELL` and for KNOB/Blurtooth with `NETWORK`
  before the fix.
- [x] Task: Rewrite `test_blueborne_wrapper_maps_vulnerability_result` to assert
  `access_level is AccessLevel.NONE`, `shell_access is False` and `success is False` for
  a `vulnerable=True` implementation, keeping `metadata["vulnerable"] is True` and the
  evidence assertion. It failed on `shell_access is True` before the fix. The docstring
  now states why the assertion moved: a detection is a finding, not a shell.
- [x] Task: Add the not-vulnerable case, asserting `metadata["vulnerable"] is False`, so
  "found it" and "did not find it" stay distinguishable now that `success` is false for
  both (`test_blueborne_wrapper_reports_a_target_that_was_not_vulnerable`).

## Phase 2: Report no access

- [x] Task: Set `access_level=AccessLevel.NONE`, `shell_access=False` and
  `root_access=False` in the dry-run branch of `BlueBorneExploit`, `KNOBExploit` and
  `BlurtoothExploitWrapper` in
  `dfs/modules/exploitation/bluetooth/exploits/__init__.py`, following the comment and
  shape already in `dfs/modules/exploitation/usb/lock_bypass.py:127-138`. The wrappers
  set `access_level` only; `ExploitResult` derives `shell_access` and `root_access` from
  it, so the three fields agree by construction.
- [x] Task: Change the live branches to `success=False` and
  `access_level=AccessLevel.NONE`, keeping `metadata["vulnerable"]` as the finding.
- [x] Task: Sweep the rest of `dfs/modules/exploitation/` for the same mapping — a
  detection assigned to an `access_level` — and either fix it here or record it in the
  plan as belonging to another vector.
  - `wifi/wps.py:289-300` already reports `NONE` when `dry_run` is set or the attack
    failed; no change.
  - `usb/lock_bypass.py:127-138` already reports `NONE` from a dry run; no change.
  - `adb_tcp/connector.py:114-115` derives `SHELL`/`NETWORK` from whether a connection
    and a shell were actually obtained, not from a vulnerability check; no change.
  - **Fixed here:** `zeroclick/exploits/cve_2025_48593.py:338` returned
    `access_level="shell"` from `_dry_run_exploit`, and the outer `ExploitResult`
    copied it (`:230`), so the zero-click dry run reported shell access while
    `success` was false. It now returns `"none"` and keeps the intent in its message.
    `tests/modules/exploitation/test_zeroclick_exploit.py` pins both the stage and the
    outer result.

## Phase 3: The CLI says what happened

- [x] Task: Read `dfs_headless_cli/exploit/bluetooth.py` for how it renders `success`,
  `access_level` and a dry run, and make a vulnerable-but-no-access result print that
  sentence instead of a bare failure. **Changed branch:** `bluetooth_exploit`, the
  `elif result.metadata.get("vulnerable")` arm between the success message and the
  `Exploit failed` line (`:182-187`), which prints
  `<target> is vulnerable to <CVE> — no access was obtained.` It runs before the
  failure arm, so a detection can never render as `Exploit failed: None`.
- [x] Task: Confirm the case record for the run keeps `vulnerable` in its metadata, and
  that a refusal or a detection still reaches the authorisation trail as the landed
  `exploit_effects_must_reach_the_case_record` track requires.
  - `tests/unit/test_exploit_outputs_reach_the_case.py::
    test_a_bluetooth_detection_reaches_the_manifest_and_the_trail` registers the
    artifact with `metadata={"success": False, "vulnerable": True}` and asserts one
    `exploit.operation` row with `success is False` and `dry_run is False`.
  - `::test_the_click_message_names_a_detection_as_no_access` pins R3 on the message.
  - Exercised by hand: a live-detection run through `bluetooth_exploit` printed the
    vulnerable sentence, wrote `success=false`, `access_level="none"`,
    `metadata.vulnerable=true`, and appended a trail row
    `{"operation": "exploit:CVE-2017-0781", "success": false, "dry_run": false}`.

## Phase 4: Verify

- [x] Task: Run `./.venv/Scripts/python.exe -m pytest
  tests/unit/test_bluetooth_exploit_registry_paths.py
  tests/modules/exploitation/test_bluetooth.py tests/unit/test_exploit_cli_wrappers.py
  tests/unit/test_tui_callback_action_matrix.py -q` — 126 passed, plus
  `tests/modules/exploitation/test_zeroclick_exploit.py` and
  `tests/unit/test_exploit_outputs_reach_the_case.py` for the sweep and the case
  record.
- [x] Task: Exercise the user-facing path: run the Bluetooth check against a lab target
  or a stub, once with `--dry-run` and once live, and read `access_level`, `success` and
  the message out of the JSON the CLI writes. Dry run (`dfs exploit --lab-mode
  --dry-run --case-dir …`): `success=true`, `access_level="none"`,
  `shell_access=false`, `root_access=false`, `metadata.dry_run=true`. Live detection
  through a stubbed implementation: `success=false`, `access_level="none"`,
  `metadata.vulnerable=true`, message "… is vulnerable to CVE-2017-0781 — no access was
  obtained."
- [x] Task: Run `ruff check`, `ruff format --check` and `ty check` — all exit 0.
- [ ] Task: Conductor - User Manual Verification 'A simulation establishes no access'
  (Protocol in workflow.md)

## Phase 5: The two result views name the finding (R4)

- [x] Task: Replace the `exploit.run.bluetooth` stub in
  `dfs_headless_cli/_tui_callback_exploit.py`, which returned
  `success=False, error="Bluetooth exploitation not yet implemented"` and an
  "is not implemented yet" message on both surfaces, with a real run of the
  registered PoCs: one row per check (`results[]`), each carrying `outcome` and
  `summary`. A request for one CVE narrows it; an unknown CVE is refused; a run
  in which no check produced a verdict is an error rather than a success.
- [x] Task: Put the verdict in one place. `classify_outcome` and
  `summarize_outcome` in `dfs/modules/exploitation/results.py` name what a run
  established — `dry_run` > `compromise` > `finding` > `clear` > `failed` — so
  the views read a field instead of each re-deriving a verdict from `success` and
  `metadata`.
- [x] Task: Render it in the Rust TUI. New
  `dfs-tui/src/app/results/exploit_context.rs` builds an **Exploit outcome**
  section (`- Finding: …`, `- Simulated: …`, `- Checked: …`), wired into
  `build_result_view_content`, and `apply_result` raises a detection as a `warn`
  toast/log instead of an `info` one.
- [x] Task: Render it in the desktop. `kokertechdfs/ui/result_view.py` shows an
  amber banner (`COLORS["warning"]`, "Finding — …") and one **Finding** line per
  detection, hides that line when there is none, and keeps the exports enabled
  because the run did complete.
- [x] Task: Verify — `pytest tests/unit/test_tui_callback_exploit.py
  tests/gui/test_result_view_payloads.py tests/unit/test_exploit_outputs_reach_the_case.py`
  (67 passed), the exploit unit/module set (412 passed), `cargo test` in
  `dfs-tui` (193 passed), `cargo clippy --workspace --all-targets -- -D warnings`,
  `ruff check`, `ruff format --check`, `ty check` and `cargo fmt --check` — all
  exit 0. By hand: the real callback payload rendered through `ResultView` shows
  the amber banner, the Finding line and enabled exports; a dry run shows no
  Finding line; the live run is refused without a lab-mode scope.

## Phase 6: The auto orchestrator keeps the detection

- [x] Task: `AutoExploiter._try_bluetooth`
  (`dfs/modules/exploitation/auto_exploit.py`) returned only a run with
  `success=True`, so a detection — `success=False` by design — was discarded and
  replaced by "No Bluetooth exploits succeeded". It now keeps the first
  detection as the vector's answer; access still outranks it.
- [x] Task: `dfs exploit auto` (`dfs_headless_cli/exploit/__init__.py`) printed
  "Automatic exploitation failed" for that result. It now prints
  `summarize_outcome(result)` in the finding arm, and the registered
  `exploit-auto` artifact keeps `vulnerable` beside `success`.
- [x] Task: Verify —
  `pytest tests/unit/test_auto_exploit.py tests/unit/test_exploit_cli_wrappers.py
  tests/unit/test_exploit_auto_authorization.py
  tests/unit/test_exploit_outputs_reach_the_case.py -q` → 69 passed, exit 0;
  `ruff check`, `ruff format --check`, `ty check` exit 0. With the two source
  files reverted, three of the four new tests failed:
  `TestTryBluetooth::test_a_detection_is_returned_instead_of_discarded`,
  `TestTryBluetooth::test_the_orchestrator_does_not_call_a_detection_all_failed`
  (the detection came back as "No Bluetooth exploits succeeded") and
  `TestAutoCLI::test_a_detection_is_named_instead_of_a_failure` ("Automatic
  exploitation failed"). The fourth, `test_access_still_wins_over_an_earlier_
  detection`, passes both ways by design: it guards the ordering of the new
  branch, not the bug.

## Risks

- `success` is read by the CLI wrappers, the TUI result view and the case record. A
  detection turning false is correct under this track's rule but changes what a scripted
  exit status means, which is why R3 requires the message to carry the finding.
- ~~The TUI's result rendering may colour a row from `success`; a vulnerable-but-no-access
  row must not read as "nothing happened".~~ Closed by Phase 5: both views read the
  per-row `outcome`, which the Rust side reverses into a warning and the desktop into an
  amber banner and a Finding line. A detection is still a completed action, so its
  result stays exportable.
- The three wrappers share a pattern but not code. Fixing one and copying the shape to
  the others is acceptable here; a shared helper would be a refactor this track does not
  need.
