# Project Tracks

This file tracks all major development tracks for the project. Each track has its own detailed plan and specification in its respective folder under `conductor/tracks/` (active) or `conductor/archive/` (archived).

Five scan sets are recorded here. The eight tracks from the first Project X-Ray
scan (`SCAN_REPORT_Dfs_20261016.md`, §8.4) were archived on 2026-10-17, the seven
from the second scan (`SCAN_REPORT_Dfs_20261020.md`, §8.4) on 2026-10-21, the
six from the third scan (`SCAN_REPORT_Dfs_20261021.md`, §9) on 2026-10-24. Of the
eight from the 2026-10-31 scan, five have landed and await only their manual
verification, two have no task ticked, and the eighth, F-1/F-4, closed on
2026-11-03. The fifth set is the 2026-11-05 scan, whose top three options were
scaffolded on request; its rank 1 was fixed before that and is not a track. The
rank order was the execution order — the ranking is impact ÷ (effort × risk), and
the ordering rationale is in report §8.4.

**Sixty-nine tracks were scaffolded from the 2026-10-25 all-modes audit**
(`conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md`). They carry no rank order,
because the audit's modes are separate axes and the finding standard forbids
reranking one axis against another; each section's own priority column is the
order within that mode.

---

## Active Tracks

Seven of the sixty-nine tracks from the 2026-10-25 all-modes audit remain open;
the other sixty-two are archived below. The two tracks that came from the CFTT
SQLite self-run rather than an audit — G-1 and G-2 — landed the day they were
written and are archived under 2026-10-30. Each carries `spec.md`, `plan.md` and
`metadata.json`. A plan's checkboxes are the record of what has landed, and a
ticked box names the test that pins it. Four of the seven have not started; the
other three — `REL-2`, `REL-4`, `REL-5` — carry a phase log saying which box
remains and why: a release tag or a CI run this repository, with no remote,
cannot produce. Severity is the audit's, not a priority order across modes.

Three root causes appeared in two modes each. They stayed as separate tracks
because each mode's finding is its own claim, and all six have landed:
`DIFF-1`/`REL-1` (the engine-only PyInstaller spec), `DIFF-9`/`SPEC-3` (the
changelog's test count) and `REL-7`/`DIFF-10` (the named setup failure when the
engine is missing) are archived below.

### diff mode — 0 open of 10

All 10 were archived; the last three (`DIFF-1`, `DIFF-9`, `DIFF-10`) on
2026-10-28, when their code was re-read against the tree and their plans ticked.
See [Archived Tracks](#archived-tracks).

### repo mode — 0 open of 10

All 10 were archived 2026-10-28. `REPO-9` and `REPO-10` were the last two, both
landed in code (`974d02a`, `db9ef37`) before their plans were read. See
[Archived Tracks](#archived-tracks).

### security mode — 1 open of 10

| Finding | Track | Type | Severity |
|---|---|---|---|
| NV-1 | [Render manifest text as plain text in the viewer](./tracks/render_manifest_text_plain_20261025/) | bugfix | needs validation |

### spec mode — 3 open of 9

| Finding | Track | Type | Axis | Severity |
|---|---|---|---|---|
| SPEC-1 | [Tick the archived acceptance criteria, or move the open ones to limitations](./tracks/archived_specs_must_show_which_criteria_were_met_20261025/) | refactor | standards | low |
| SPEC-7 | [State the DNS adjacency rule in the docstring the spec names](./tracks/dns_adjacency_rule_belongs_in_the_named_docstring_20261025/) | refactor | spec | low |
| SPEC-8 | [Give `report integrity --check` one meaning for exit 1, or document both](./tracks/one_meaning_for_the_integrity_check_exit_status_20261025/) | refactor | spec | low |

### perf mode — 0 open of 10

All 10 were archived 2026-10-28; see [Archived Tracks](#archived-tracks).

| Finding | Track | Type | Severity |
|---|---|---|---|

Every perf track is blocked on a measurement: none of these costs was measured,
so each plan opens with a Measure phase and no speed-up is claimed.

| Finding | Track | Type | Severity |
|---|---|---|---|

### ui mode — 0 open of 10

All 10 were archived 2026-10-28; see [Archived Tracks](#archived-tracks).

| Finding | Track | Type | Severity |
|---|---|---|---|

Reviewed statically: no window was opened, so visual, contrast and screen-reader
claims are not part of these tracks.

| Finding | Track | Type | Severity |
|---|---|---|---|

### release mode — 3 open of 10

The release gate in the audit is `ship with conditions`: `REL-1` and `REL-2` were
the conditions. `REL-1` landed in `db9ef37` and is archived; the three tracks
that remain are the ones whose proof needs a tag or a runner, not a diff.

| Finding | Track | Type | Severity |
|---|---|---|---|
| REL-2 | [Build and start the frozen bundle in CI](./tracks/the_shipped_bundle_must_be_built_and_started_by_the_gate_20261025/) | feature | high |
| REL-4 | [Produce a checksummed release artifact from a tag](./tracks/a_release_must_ship_a_verifiable_artifact_20261025/) | feature | medium |
| REL-5 | [Install the built wheel and run its entry point](./tracks/the_built_wheel_must_be_installed_and_run_20261025/) | feature | medium |

### 2026-10-31 scan — 2 not started, 5 awaiting manual verification, 1 archived

These eight come from `SCAN_REPORT_Dfs_20261031.md` §9, a tri-scale scan of
`98efb7b` that profiled all 1,159 tracked files and read about 110 of them in six
delegated module passes. They are a separate set from the sixty-nine above: the
2026-10-25 audit's modes are its own axes, and reranking one against the other
would compare different claims. Each plan's first phase is the red test for its
finding. The order is the report's §8.4 ratio, not a severity order.

Five of the seven below carry every implementation task ticked and only their
manual-verification checkpoint unticked — one per phase for
`stop_blocking_the_event_loop_on_close_and_export`, hence its three. The code
has landed; the open boxes record what a human has not yet done, not unstarted
work. The other two, `disclose_every_forensics_cap` and
`narrow_the_event_chain_claim_and_anchor_it_outside_the_case`, have no task
ticked. F-1/F-4 closed on 2026-11-03 and is listed under Archived Tracks below.

Three of them carry a resolution the persona pass changed, and the plan says so:
F-10's refusal is written to the authorisation trail, not into the case's event
chain; F-18's close keeps its wait and makes it visible rather than detaching a
device call from the window that can cancel it; and F-16's anchor must leave the
case, because one stored inside it is rewritable by whoever tampered with the
events.

| Finding | Track | Type | Severity |
|---|---|---|---|
| F-9, F-10 | [An exploit's output and its refusal must both reach the case record](./tracks/exploit_effects_must_reach_the_case_record_20261031/) | bugfix | high |
| F-12, F-13 | [An action that did not run must not report success](./tracks/an_action_that_did_not_run_must_not_report_success_20261031/) | bugfix | high |
| F-17 | [Wire the device quick actions to actions that exist](./tracks/wire_the_device_quick_actions_20261031/) | bugfix | high |
| F-2, F-3 | [Read the WAL's own header before reporting its transactions](./tracks/read_the_wal_before_trusting_it_20261031/) | bugfix | high |
| F-18, F-19, F-20 | [Stop blocking the event loop when a window closes or a case exports](./tracks/stop_blocking_the_event_loop_on_close_and_export_20261031/) | bugfix | high |
| F-5, F-6, F-14 | [Disclose every cap the analyses apply](./tracks/disclose_every_forensics_cap_20261031/) | bugfix | medium |
| F-8, F-16 | [Narrow the event-chain claim, then anchor the record outside the case](./tracks/narrow_the_event_chain_claim_and_anchor_it_outside_20261031/) | refactor | medium |

### 2026-11-05 scan — 8 awaiting manual verification

These four are the top of `SCAN_REPORT_Dfs_20261105.md` §8.4, scaffolded on
request on 2026-11-05. That scan profiled all 1,230 tracked files and read about
150 of its 777 Tier-1 files in full or in cited windows through six area passes.
The set is separate from every set above for the same reason the 2026-10-31 one
is: a different tree at a different commit (`60d9fc1`), and reranking one scan's
claims against another's would compare different evidence.

All eight have landed and carry only their manual-verification checkpoints
unticked. The fifth, from ranks 21 and 25 of the same table, was scaffolded and
implemented on 2026-11-08 after a survey of what §8.4 still had open; F-25 rides
with F-24 because the durable error slot is what makes a startup failure visible
at all, and the red test found the failure reading `Loaded 0 modules` — a
success sentence over a broken install. The sixth, F-16 (rank 22), is a track of
its own rather than a phase in `disclose_every_forensics_cap`: that plan's
nineteen unticked boxes are not this work, and the registry reads a plan's state
from its checkboxes. The report's traffic and APK rollups now count and sum every
analysis the case holds, and say `showing 5 of 6` where the cards stop. The
seventh, F-1 (rank 12), was taken on 2026-11-09 as the next open high-severity
row: `parse_directory_as_aleapp` read the ALEAPP import *or* the registered
parsers, so one unrelated `.tsv` in a dump suppressed every registered parser,
and `parse_app_data_artifacts` short-circuited on the same guess. Both channels
run now and `summary.registry_artifact_count` names the registry's share of
`artifact_count`; the spec records why the report's "positive detection" remedy
was not taken. The eighth, F-2 (rank 13), followed on the same day:
`build_timeline_report` dated an untimed media, location, Wi-Fi or Bluetooth
record from the mtime of the JSON copy it read, so acquisition time sorted as the
newest observation in the case and the record was counted in `undated_items` as
well. That fallback is gone, `TimelineEvent.ts_source` names the one inference
left — a media time parsed from the evidence's own file name — and both timeline
surfaces print how many times were inferred.

The report's rank 1 — `dfs analyze evidence` dropping the `failed_files` list,
F-5 — was fixed on 2026-11-05 (`09f97d0`) before this scaffold, so it is not a
track. These four are ranks 2 to 5, in the report's rank order, which is its
execution order: each is a one-to-three-commit fix whose acceptance is a test
that must fail first. The §8.4 options that neither a track nor one of the named
fixes below covers are still advice in the report, not planned work; F-14
(rank 5) was taken on request after F-11 landed.

Three of those options were taken on request on 2026-11-08 and fixed without a
track, each with a test that was red first: F-20, a result carrying
`evidence_count` exported as a chain-of-custody document listing none
(`f6c4206`); F-21, closing a window during a bundle export joining the thread
with a bare `wait(5000)` and nothing painting (`e80c85c`); and F-8, a set but
unresolvable `DFS_WORDLIST_ROOT` skipping the sandbox check entirely
(`312e77a`). They are named here so the report cannot be read as saying they
are still open.

| Finding | Track | Type | Severity |
|---|---|---|---|
| F-4 | [The signing key is not for everyone](./tracks/the_signing_key_is_not_for_everyone_20261105/) | bugfix | high |
| F-10 | [A simulation establishes no access](./tracks/a_simulation_establishes_no_access_20261105/) | bugfix | high |
| F-11 | [A rogue AP must hand out a lease](./tracks/a_rogue_ap_must_hand_out_a_lease_20261105/) | bugfix | high |
| F-14 | [A bundle must not carry what it does not own](./tracks/a_bundle_must_not_carry_what_it_does_not_own_20261105/) | bugfix | high |
| F-24, F-25 | [A failure must survive the next message](./tracks/an_error_must_survive_the_next_message_20261108/) | bugfix | medium |
| F-16 | [Disclose the network-analysis slice](./tracks/disclose_the_network_analysis_slice_20261108/) | bugfix | medium |
| F-1 | [Detect ALEAPP positively](./tracks/detect_aleapp_positively_20261109/) | bugfix | high |
| F-2 | [A timestamp must say where it came from](./tracks/a_timestamp_must_say_where_it_came_from_20261109/) | bugfix | high |

---

## Archived Tracks

The spec, phase log, and `metadata.json` (including any limitation the track
recorded) travel with the directory.

### Archived 2026-11-05 (2026-10-31 advisory, ENHANCE-1 to ENHANCE-10)

The five shortlisted items from `conductor/audits/ADVISORY_Dfs_20261031.md` §2 and
the next five of its Enhance list, in the report's rank order. All ten plans are
fully ticked and none carries a manual-verification checkpoint, so the set closed
without a human gate; the directories moved here on 2026-11-05, the day the
registry started deriving its counts from the plans. The advisory's remaining 79
findings are still advice in the report, not planned work.

| Finding | Track | Type | Phases | Verification record |
|---|---|---|---|---|
| ENHANCE-1 | [The failure count must not be the display cap](./archive/the_failure_count_must_not_be_the_display_cap_20261101/) | bugfix | 4 | `iter_acquisition_failures` walks breadth-first and `collect_acquisition_failures` is an `islice` of it, so `limit` bounds the slice and not the walk; `summarize_acquisition` reports `failed_total` and `(showing 50 of 80)`, and the report context appends `... and N more not listed` after the ten details it prints. Pinned by the 80-failure, under-the-cap and ordering cases in `tests/unit/test_acquisition.py` and the rendered case in `test_report_partial_acquisition.py` — red on a missing `failed_total` and on `failures[0]["source"] == "deep-59"` before the walk order changed. Seven test files exit 0; ruff, format and `ty` clean. |
| ENHANCE-2 | [Rapid Triage must dispatch actions that exist](./archive/triage_must_dispatch_actions_that_exist_20261101/) | bugfix | 3 | Stage 3 dispatches `security.app_sweep`, and the stage whose only candidate (`crypto.wallets`) needs a `path` the wizard cannot supply is removed, so the wizard runs four stages instead of five. `test_every_triage_stage_dispatches_an_action_that_exists` checks every stage id against `build_action_registry()`; `tests/gui/test_gui_enhancements.py` exit 0, 20 passed. The metadata records why the advisory's expected two-id rename did not fit: the wallet action exists, its input does not. |
| ENHANCE-3 | [A requested signature must change the exit status](./archive/a_requested_signature_must_change_the_exit_status_20261101/) | bugfix | 3 | `_signature_failure_reason` returns `None` only for `signed`; `chain-of-custody` registers the document and then exits 1 with the reason on stderr, `certify` exits `code or 1` so a case-record failure keeps its own status, and the TUI handler names the saved path and the missing signature. Pinned by two `tests/unit/test_report_cli.py` cases and the TUI twin, each patching `shutil.which` to `None` so the real signer's `unavailable` branch runs — red at exit 0 with `ok: True`. The document and its recorded `signature_status` survive the refusal. |
| ENHANCE-4 | [The PowerShell fallback must be tokens](./archive/the_powershell_fallback_must_be_tokens_20261101/) | bugfix | 3 | `Get-DfsCommand` returns a token array, with the leading comma that stops PowerShell unrolling a one-element array to a bare string; `Invoke-DfsExec` splats the prefix and the caller's arguments, and `Invoke-DfsJson`, `Get-DfsSubcommands` and `Invoke-Dfs` route through it. `tests/unit/test_powershell_module.py` imports the real module in `pwsh` with a temp `python.cmd` that records its argv — red as `The term 'python -m dfs' is not recognized` — and skips, never passes, where `pwsh` is absent. A `pwsh` smoke test on the installed path returned the subcommand list and 0 device rows at exit 0. |
| ENHANCE-5 | [Feed sync must not lock every feed after the first](./archive/feed_sync_must_not_lock_every_feed_after_the_first_20261101/) | bugfix | 3 | `add_iocs` takes an optional `con`; given one it neither commits nor closes, and the sync commits after each feed's state write and rolls back before recording a feed's error. Pinned by `test_two_feeds_in_one_sync_do_not_lock_each_other_out` — red as `['updated', 'error']` for two `stix_url` feeds with `force=True` — with `test_ioc_db.py` and `test_intel_cli_commands.py` exit 0. Recorded consequence: a feed that fails halfway keeps no indicators at all, because a half-readable set is worse than a named failure. |
| ENHANCE-6 | [One integrity verdict for both surfaces](./archive/one_integrity_verdict_for_both_surfaces_20261101/) | bugfix | 3 | `render_integrity_text` in `dfs/modules/reporting/context.py` is the one renderer: every field through `.get`, and a `ValueError` when the summary block is absent — a malformed report, not a case with zero artifacts — which the CLI turns into a `ClickException` and the TUI's copy delegates to. Pinned by the TUI verdicts and their equality with the CLI text in `tests/unit/test_record_verdict_surfaces.py` — red on `- External (outside the case):` being absent and the two texts differing. Four test files exit 0. |
| ENHANCE-7 | [A substituted seal path must not read as verified](./archive/a_substituted_seal_path_must_not_read_as_verified_20261101/) | bugfix | 3 | `verify_artifact_seal` tracks a substituted path and returns `verified-elsewhere` with both paths, keeping `verified` for the path the seal recorded. Pinned by `test_a_seal_verified_beside_the_signature_is_not_verified`, which seals `a/x.bin` and then moves file and seal into `moved/` — red as `verified` for a path the seal never named. The roundtrip, tamper, unreadable and wrong-key cases are unchanged. |
| ENHANCE-8 | [A TCP serial must still name the triage summary](./archive/a_tcp_serial_must_still_name_the_triage_summary_20261101/) | bugfix | 3 | `safe_record_name` moved to `dfs/core/path_safety.py` and is re-exported through `_scope_case` for the exploit commands that import it from there; the serial is sanitized in the summary's filename and a failed write sets an error status instead of a silent success. Pinned by `test_a_tcp_serial_still_writes_and_registers_the_triage_summary` with serial `192.168.1.5:5555` — red as no file, so nothing registered. `tests/gui/test_gui_enhancements.py` 21 passed; the exploit wrapper and path-safety tests exit 0. |
| ENHANCE-9 | [A request line must not claim https](./archive/a_request_line_must_not_claim_https_20261101/) | bugfix | 3 | `_request_url` joins host and path with no scheme; request records carry `scheme` and `scheme_inferred`, and `_review_notes` fires on `scheme_inferred` as well as on an explicit `http://`. Pinned by four cases in `tests/unit/test_network_api_discovery.py` — red as a `url` beginning `https://`, an absent `scheme` and a note that never fired. The four network parser files exit 0. |
| ENHANCE-10 | [The runtime script must escape operator input](./archive/the_runtime_script_must_escape_operator_input_20261101/) | bugfix | 3 | `pat`, `pattern`, `protection`, `pat_type` and `output_path` are interpolated with `json.dumps` in both runtime templates. Pinned by two `tests/unit/test_runtime_modules.py` cases that capture the generated source with a stub manager and assert the escaped literal is present and the single-quoted form gone; ruff, `ruff format --check` and `ty` clean. Recorded limitation: the script is proven well-formed, not accepted by Frida — no device was attached, so no `SyntaxError` was reproduced end to end. |

### Archived 2026-11-03 (2026-10-31 scan, F-1/F-4)

The first of the eight 2026-10-31 findings. A registered artifact whose parser
raised was caught, logged as nothing and skipped, so `artifact_count` read as
"this device held no SMS" — and the timeline one level up repeated it, for a
corrupt `case_manifest.json` (a zero-event report) and for one undecodable
payload beside sources that parsed (the whole report was lost). The two item
caps and the 1 MB skip were silent in the same way.

| Finding | Track | Type | Phases | Verification record |
|---|---|---|---|---|
| F-1, F-4 | [A forensics parse failure must not read as absent evidence](./archive/forensics_parse_failures_must_not_read_as_absent_20261031/) | bugfix | 6 | `summary` carries `failed_files`, `truncated_scan` and the reached `scan_caps`, and a later unreadable sibling in the same family is read and named after a readable one. Timeline sources carry `status` and `error`, a corrupt manifest puts `manifest_error` in the report, and valid events survive both. A saved `parsed_artifacts.json`'s own failures and cap reach the timeline as a `failed` source instead of an empty one, whose reason reads `scan capped (app_data=40, file_bytes=1000000)` rather than a dict repr, and a case-relative artifact path resolves against the case root. `pytest tests/unit -k "forensics or timeline or tui_callback"` — 171 passed, exit 0; `pytest tests/unit/test_forensics_timeline.py tests/unit/test_forensics_cli_commands.py` — 38 passed after the wording change; `ruff check`, `ruff format --check`, `ty check` and `scripts/check_doc_paths.py` clean. Manual checkpoint confirmed by the user: `dfs forensics parse --input-dir .scratch/manual-verify` printed `Parsed 1 artifact groups; 1 failed file(s)`, `dfs forensics timeline --sms …` printed `Timeline incomplete: 1 failed source(s)`, and `--case-dir` kept `event_count: 1` with a `failed` `parsed_artifacts` row. Limitations recorded in the plan: a reason names at most five failed paths (the count is always complete), and a second *readable* file in one family is still skipped by design. |

### Archived 2026-10-30 (CFTT SQLite self-run)

The two report-level gaps from
`docs/CONFORMANCE_CFTT_sqlite_recovery_20261030.md`, the fifth observation in
its section 4 (which turned out to be the same class of defect), and SFT-08's
sequencing half, which had only a frame list behind it. The tool did the work in
every case and the payload did not say so, so each closed with a test that pins
the sentence a reader sees, not only the value. The run's other two
gaps — G-3 (a recovered value is not a row) and G-4 (no fragment names its
table) — need a page/cell parser rather than a flag and stay as limitations in
the report.

| Finding | Track | Type | Phases | Verification record |
|---|---|---|---|---|
| G-1 | [Report the SQLite header's journal version, not the opened copy's](./archive/report_the_header_journal_version_20261030/) | bugfix | 4 | `pragma` gained `header_journal_mode`, `write_version`, `read_version` and `journal_mode_source: "connection"`, read from header bytes 18–19 instead of from a PRAGMA, and `dfs forensics sqlite` prints `Journal mode: header says wal (write 2, read 2); opened copy says delete` when the two disagree. `pytest tests/conformance tests/unit/test_forensics_sqlite_analyzer.py -q` — 42 passed, exit 0; `ruff check`, `ruff format` and `ty check` clean. The report's SFT-01 verdict moved from partially to as expected. |
| G-2 | [Report the fragment cap and whether it was reached](./archive/the_fragment_cap_must_say_it_was_reached_20261030/) | bugfix | 4 | `summary` carries `max_fragments` and `fragment_cap_reached`; each source is asked for one fragment past the cap, so a scan that ends exactly at the cap is not called capped. The command, its case metadata, the TUI callback and the Rust TUI's context line all repeat it. `pytest tests/conformance tests/unit/test_forensics_recovery.py tests/unit/test_forensics_cli_commands.py tests/unit/test_forensics_sqlite_analyzer.py -q` — 66 passed, exit 0; `cargo test --offline` in `dfs-tui` — 188 passed; `ruff check`, `ruff format`, `ty check` and `cargo fmt --check` clean. |
| SFT-08 | [Report the WAL's transactions and their frame ranges](./archive/the_wal_transaction_sequence_must_be_reported_20261030/) | feature | 4 | WAL sources carry `commit` and `db_pages_after_commit` from bytes 4–8 of the frame header, the payload carries `wal_transactions` with frame, byte and page ranges (a tail with no marker is uncommitted), the summary carries two counts, and `dfs forensics recover` prints `WAL: 3 transactions (3 committed): frames 0-1, frames 2-114, frames 115-120`. The generated SFT-03 action reports its creation, insert and delete/modify commits; NIST's `sft-03-WAL` file one transaction over frames 0–15 ending at 43 pages. Sequencing met, timelining not attempted — a frame carries no time — so the verdict stays partially as expected. `pytest tests/conformance tests/unit/test_forensics_recovery.py tests/unit/test_forensics_cli_commands.py -q` — 71 passed, exit 0; `ruff check`, `ruff format --check` and `ty check` clean. |
| §4 observation | [Count the sidecars in the recovery totals](./archive/recovery_totals_must_count_the_sidecars_20261030/) | bugfix | 4 | `summary.size_bytes` and `scanned_bytes` sum over the database and each sidecar present, and `truncated` is true when any of them was cut at `--max-bytes`. The generated SFT-03 WAL action moved from 4,096 bytes reported to 502,648 of 502,648; NIST's `sft-03-WAL` file reads 242,080 of 242,080 (176,128 + 65,952). `pytest tests/conformance tests/unit/test_forensics_recovery.py tests/unit/test_forensics_cli_commands.py -q` — 67 passed, exit 0; `ruff check`, `ruff format --check` and `ty check` clean. |

### Archived 2026-10-28 (2026-10-25 audit)

The sixty-two tracks from that audit that have landed, archived in passes as each
was re-read against the tree. Fifteen of them had already landed in code while
their plans still read as open — `DIFF-5`, `REPO-7` and `REPO-8` in the first
pass, and the twelve archived on 2026-10-28 — so their phase logs name the commit
and leave unticked any reproduction box this pass could not execute, rather than
ticking a red state nobody watched. The directory is the record: `plan.md`
carries the red state the finding was reproduced from, the test that pins it, and
any limitation the track chose to leave open.

| Finding | Track | Type | Phases | Verification record |
|---------|-------|------|--------|---------------------|
| DIFF-1 | [Bundle the lazy CLI groups in the engine-only spec too](./archive/bundle_lazy_cli_groups_in_engine_spec_20261025/) | bugfix | 3 | `packaging/dfs.spec` imports `_LAZY_COMMANDS` from `dfs_headless_cli.main` and appends `CLI_COMMAND_MODULES` to its hidden imports; `test_both_specs_bundle_the_lazy_cli_groups` requires the block in both specs. On the real frozen `dist/dfs/dfs.exe`, `extract --help` and `report generate --help` load the lazily imported groups and `report generate` on a fresh case exited 0 with the HTML written — the command that used to raise `ModuleNotFoundError`. |
| DIFF-2 | [Give a directory pull the same partial-then-publish rule](./archive/publish_directory_pulls_atomically_20261025/) | bugfix | 3 | `pull_directory` transfers into `.<name>.part` beside the destination and publishes with one `os.replace` only after adb reports success; a non-zero exit or an exception discards the partial and leaves an earlier tree alone. Pinned by `tests/unit/test_adb_tcp_extractor_paths.py::test_a_failed_directory_pull_leaves_no_partial_tree` and `test_a_completed_directory_pull_publishes_the_tree`. |
| DIFF-3 | [Keep the private evidence copy inside the case, not the system temp directory](./archive/keep_evidence_copies_inside_the_case_20261025/) | refactor | 3 | `dfs/core/sqlite_io.py` makes the private copy under `<case>/.dfs-evidence/` and registers it with `dfs.core.cleanup.register_temp_path`, so a WAL read never writes evidence into the system temp directory. `test_a_killed_read_leaves_no_evidence_copy_in_the_temp_directory` kills a reader mid-read and asserts `%TEMP%` gains nothing; forced back to the temp form it fails on the leaked `dfs-evidence-*` name. |
| DIFF-4 | [Do not turn an arbitrary directory into a case store when a scope is created](./archive/refuse_a_scope_outside_a_case_20261025/) | bugfix | 3 | `create_scope` now requires `CaseStore.exists(case_dir)` or an existing manifest before it writes, and raises `AuditTrailError` naming the path otherwise, so a mistyped `--case-dir` cannot become a case store; `CaseStore.open` keeps its creating behaviour for the lifecycle that owns it. Pinned by `tests/unit/test_exploit_case_audit.py`: `test_a_scope_refuses_a_directory_that_is_not_a_case`. |
| DIFF-5 | [Say the trail write failed instead of "Unexpected error"](./archive/name_a_failed_audit_trail_write_20261025/) | bugfix | 3 | `AuditTrailError` derives from `DfsError`, so `DfsCommand.invoke`'s existing ladder turns it into a Click error carrying its own sentence — "the operation ran but its record could not be written to the case at …" — instead of the generic "Unexpected error" a bare runtime error produced. Pinned by `tests/unit/test_exploit_case_audit.py::test_the_cli_reports_a_trail_failure_by_its_message`, which asserts the message arrives and the generic text does not. |
| DIFF-6 | [Record an operation in the case even when its scope came from another manager](./archive/record_operations_for_unknown_scopes_20261025/) | bugfix | 3 | A scope id the manager never created is resolved against the case's own event chain keyed by the case directory, and the operation is written as an `exploit.operation` event; a scope that exists nowhere raises instead of being skipped, and a dry run stays in memory. Pinned by `tests/unit/test_exploit_case_audit.py`: `test_an_unknown_scope_refuses_or_writes_the_case_it_is_given` and `test_an_unknown_scope_dry_run_stays_in_memory`. |
| DIFF-7 | [Do not claim a deauthentication that never ran](./archive/reject_a_non_positive_capture_window_20261025/) | bugfix | 3 | `dfs_headless_cli/exploit/wifi.py` refuses a non-positive `--timeout` at the Click boundary, and `dfs/modules/exploitation/wifi/handshake.py` uses the deauthentication wording only when `deauth_sent` is true, so a window that never ran is never described as one that did. Pinned by `tests/unit/test_wifi_handshake_paths.py`: `test_deauth_capture_refuses_a_non_positive_window`. |
| DIFF-8 | [Remove the partial when publishing fails](./archive/discard_the_partial_when_publish_fails_20261025/) | bugfix | 3 | The publish is wrapped in `try: … except BaseException: discard_partial_transfer(partial); raise`, so a failed rename removes only the `.part` path and never the destination an earlier pull wrote. Pinned by `test_a_publish_failure_removes_the_partial_tree` in `tests/unit/test_adb_tcp_extractor_paths.py`. |
| DIFF-9 | [Correct the executive-seal test count in the changelog](./archive/correct_the_executive_seal_test_count_20261025/) | docs | 3 | The entry reads "Pinned by five tests — the verified, invalid, unverified, empty and unchecked seal states", and all five exist in `tests/unit/test_record_verdict_surfaces.py` (counted 2026-10-28). |
| DIFF-10 | [Fail the bundle build with a named message when the engine is missing](./archive/name_the_missing_engine_in_the_bundle_build_20261025/) | refactor | 3 | Both specs wrap the `_LAZY_COMMANDS` import and raise a `RuntimeError` naming `pip install -e .` and `maturin develop`; the guard tests are parametrised over both specs and `test_both_specs_name_the_fix_when_the_engine_is_missing` requires the sentence in each. `dfs.spec` gained it on 2026-10-28, when it started importing the table. |
| REPO-1 | [Stop reporting a failed wallet lookup as an address with no funds](./archive/wallet_lookup_failure_must_not_look_unfunded_20261025/) | bugfix | 3 | `WalletLookup` carries `status` (`ok` / `empty` / `failed`) and `error`, filled on the answered, empty and raising paths; an unsupported kind is `failed` with its reason, not a zero balance. `list_wallet_transactions` returns `WalletTransactions`, a `list` subclass that keeps the TUI payload a JSON list while carrying `status`/`error`, so a failed request is no longer the same `[]` as an empty one. Pinned by six tests in `tests/unit/test_wallet_lookup.py`, including `test_a_failed_lookup_is_not_reported_as_an_unfunded_address`. |
| REPO-2 | [Stop asserting a root requirement when the provider query merely found nothing](./archive/unrooted_fallback_must_not_report_root_required_for_an_empty_provider_20261025/) | bugfix | 3 | `provider_query_result` returns a `ProviderQuery(rows, failed, error)`, and `_rows_or_raise` raises `ProviderReadError`, a `DeviceError`, only when the query never ran, naming the data ("Unable to read SMS messages from the content provider"). An empty provider answer is a successful empty extraction, and the SMS, call-log and contacts extractors all go through it. Pinned by five tests in `tests/unit/test_provider_fallback.py`, including `test_provider_query_result_separates_an_empty_answer_from_a_failed_query`; the covering run was 46 passed, exit 0. |
| REPO-3 | [Stop resetting an indicator's first_seen on every feed sync](./archive/feed_sync_must_not_reset_first_seen_20261025/) | bugfix | 3 | `add_iocs` now writes `ON CONFLICT(ioc) DO UPDATE SET kind=excluded.kind, source=excluded.source, first_seen=MIN(iocs.first_seen, excluded.first_seen)`, so a re-import refreshes the labels and keeps the earliest sighting, and `list_iocs`'s `ORDER BY first_seen DESC` is a sighting order again. Pinned by `test_feed_sync_keeps_the_earliest_first_seen` and `test_a_reimport_refreshes_kind_and_source_but_not_first_seen`. |
| REPO-4 | [Report a missing column instead of silently selecting NULL for it](./archive/missing_columns_must_not_be_silent_nulls_20261025/) | bugfix | 3 | Browser entries and Telegram and Signal messages carry `missing_columns`, naming the columns a fallback ladder substituted, so an unreadable payload, title or date is no longer indistinguishable from a stored NULL; every rung keeps its `ORDER BY date DESC`. Pinned by `test_a_missing_date_column_is_reported_not_presented_as_undated` in `tests/unit/test_extraction_sms.py` and the browser and messaging row tests. |
| REPO-5 | [Report a capped SQLite analysis as truncated](./archive/sqlite_analysis_must_report_truncation_20261025/) | bugfix | 3 | `analyze_sqlite` counts `sqlite_master` separately from the capped object read and reports `truncated` and `hidden_count` in `summary`, leaving `table_count` and `object_count` as they were; 205 tables at `max_tables=200` yields `hidden_count == 5`. The CLI and the TUI panel now print `showing 200 of 205`, and the case registration metadata records both fields. Pinned by four tests in `tests/unit/test_forensics_sqlite_analyzer.py`. |
| REPO-6 | [Stop holding the HTTP rate-limit lock while sleeping](./archive/rate_limit_must_not_hold_the_lock_across_sleep_20261025/) | bugfix | 3 | No code changed: `_rate_limit` in `dfs/core/http.py` already computed the wait under `_rate_lock` and slept after leaving the block. `tests/unit/test_core_http.py` pins both halves — `test_rate_limit_concurrent_hosts_do_not_serialise` requires two hosts to finish inside `2 x interval`, `test_rate_limit_concurrent_same_host_calls_stay_spaced` requires one host's second call to start at least `0.9 x interval` after the first. |
| REPO-7 | [Stop inventing first_seen for indicators taken from a feed snapshot](./archive/feed_records_must_not_invent_first_seen_20261025/) | bugfix | 3 | OTX records read the indicator's `created`, then the pulse's; `parse_stix_bundle_for_iocs` attaches the STIX object's `created` (else `modified`) as `IocMatch.feed_timestamp`, and `feed_records()` in `dfs/modules/intelligence/ioc_db.py` is the single place a match becomes a record, so a feed sync and `dfs intel stix|taxii --db` date a row alike. `IocRecord.first_seen_source` records `feed`, `import` or `unknown` in a column `init_db` adds to older databases, and the upsert keeps the provenance of the timestamp it keeps. Pinned by seven tests in `tests/unit/test_ioc_db.py` and `test_intel_cli_commands.py::test_intel_stix_dates_a_db_row_by_the_bundle`. |
| REPO-8 | [Report a TAXII parse failure instead of mining the broken body as text](./archive/parse_failure_must_not_fall_back_to_text_mining_20261025/) | bugfix | 3 | `load_stix_indicators_from_url` and `load_taxii_indicators` record a parse failure through `_record_parse_failure` and return no matches, and `_load_feed_records` raises `IntelligenceError` so the feed's sync row reads `error` rather than `updated` with zero indicators. A `raw_url` feed still mines text, because that is what it is. Pinned by `tests/unit/test_intelligence_cve_ioc_vt.py::test_ioc_stix_and_taxii_reject_unparseable_bodies`. |
| REPO-9 | [Do not promote a child whose parent fell outside the chain cap to a root](./archive/chain_cap_must_not_promote_children_to_roots_20261025/) | bugfix | 3 | A parent outside `_CHAIN_MAX_NODES` sets `hidden_parent` and a count on the surviving node, and `is_root` requires no parents **and** no hidden parent, so a capped child is not drawn as a dependency-free origin. It also now *says* so: a dashed stub edge, an accessible label and tooltip naming the count, a summary sentence counting the capped parent links and a legend entry, because "not a root" on its own left the node looking like one whose parents were never registered. Pinned by `tests/unit/test_reporting_html.py::test_chain_cap_does_not_promote_a_hidden_parent_to_root` and `test_a_capped_parent_is_marked_not_drawn_as_a_root`. |
| REPO-10 | [Stop stat-ing the whole HTTP cache directory on every cache write](./archive/cache_eviction_must_not_scan_on_every_write_20261025/) | refactor | 3 | `_cache_put` counts writes and calls `_evict_disk_cache` only past `_mem_cache_max`, and the eviction re-syncs the counter to the directory it pruned; a cache inherited from an earlier process is counted by one listing on the first write rather than trusted from zero. Pinned by `tests/unit/test_http_cache_memory.py::test_disk_eviction_scans_are_amortised` and `::test_a_cache_left_by_an_earlier_process_is_counted_before_the_next_write`. |
| SEC-1 | [Quote for the su -c wrapper, not only for a bare shell](./archive/quote_for_the_su_wrapper_20261025/) | bugfix | 6 | One two-level helper in `dfs/core/shell.py` (`shell_quote`, `su_shell`, `su_argv`, `su_cp_command`, `su_copy_command` with its `cat` fallback, `su_remove_command`) serves all five call sites, so `su -c` receives exactly one script argument. `tests/unit/test_sh_quote.py` (13 passed, `-k wrapper` 4) parses the built command for a path containing a double quote and `$(id)`, and scans `dfs/**/*.py` for a second quote helper, finding only `core/shell.py`. |
| SEC-2 | [Write the snapshot key with owner-only permissions](./archive/restrict_snapshot_key_permissions_20261025/) | bugfix | 3 | `_write_private_key` opens the key with `os.O_WRONLY \| os.O_CREAT \| os.O_TRUNC \| os.O_BINARY` at mode `0o600` and writes through that descriptor, chmod'ing only to narrow a key an earlier run left wider. `tests/unit/test_forensics_snapshot.py` records the flags and mode of the open, which a final-mode check cannot distinguish, and `test_snapshot_key_is_owner_only_and_narrows_an_existing_key` pins the end-to-end behaviour. The POSIX mode assertion is skipped on Windows. |
| SEC-3 | [Redact secret-bearing CLI options before they are logged](./archive/redact_secret_cli_params_20261025/) | bugfix | 6 | `_SECRET_PARAM_RE` in `dfs/core/cli_instrumentation.py` now covers `pin`, `passphrase` and `psk` beside the names the plan listed, and both the `cli_start` params and the crash report's `extra` use the filtered copy while the command still receives the real value. A secret that was never supplied stays `None` rather than reading `***`. `tests/unit/test_cli_instrumentation.py` (4 passed) pins the log, the formatted report and the non-secret case. |
| SEC-4 | [Cap the response body the threat-intel client reads](./archive/cap_http_response_body_20261025/) | bugfix | 3 | `_read_capped` prefers `read1`, then asks `read(_RESPONSE_READ_CHUNK)`, so a one-byte-forever body is stopped at the 32 MiB ceiling however it is read; only a reader that accepts no amount at all is read whole and bounded afterwards. The refusal is an `HttpError` naming the cap rather than the generic `HTTP GET failed`. Pinned by `test_core_http.py`: the `read`-amount double, a body under the ceiling, and the existing `read1` path. |
| SEC-5 | [Bound the number of archive members, not only their bytes](./archive/cap_archive_member_count_20261025/) | bugfix | 3 | `MAX_EXTRACT_ENTRIES` (100,000) is checked before each member is written, and the tar branch of the USB backup extractor — which bounded bytes and counted nothing — now stops at `MAX_BACKUP_ENTRIES` (1,000,000). Both are raisable per call (`max_entries`, and `--max-entries` on `exploit usb backup-extract`), the constant remaining the default. Pinned by `test_archive_extraction_limits.py` and `test_usb_backup_content_paths.py`. |
| SEC-6 | [Reject Windows device names and trailing dots in archive members](./archive/reject_windows_device_names_20261025/) | bugfix | 3 | `validate_archive_member` refuses a component whose stem is a reserved device name case-insensitively and any component ending in a dot or a space. `_member_name_text` normalises separators without stripping, because `validate_user_path_text`'s strip had erased the trailing space and returned `assets/x` for a member named `assets/x `; the check runs on every platform, not behind `os.name`. Pinned by `tests/unit/test_path_safety_phase4.py`: `test_windows_names_are_refused_in_archive_members` and `test_windows_names_trailing_space_is_refused_not_stripped`. |
| SEC-7 | [Create the HTTP cache key with its final mode, not chmod after](./archive/create_http_cache_key_exclusively_20261025/) | bugfix | 3 | Creation uses `O_WRONLY\|O_CREAT\|O_EXCL` with `0o600` instead of chmod after, plus `O_BINARY`: without it a key containing `0x0a` was written longer than 32 bytes and every cache write failed. A bad key now raises `HttpError` naming the path and the 32-byte expectation. Pinned by `test_a_key_containing_a_newline_byte_is_written_verbatim` and `test_a_corrupt_key_length_is_named_not_swallowed`. |
| SEC-8 | [Stream the unencrypted snapshot instead of reading it whole](./archive/stream_unencrypted_snapshot_20261025/) | refactor | 3 | `_copy_streamed` copies with `shutil.copyfile` and unlinks the destination on any `BaseException`, so a 32 MiB archive copies with a `tracemalloc` peak below 4 MiB (`test_snapshot_streams_a_large_archive_with_flat_memory`). The `.meta.json` sidecar is written only once the artifact exists, so a failed copy leaves no metadata describing a snapshot never produced (`test_a_failed_snapshot_leaves_no_metadata_behind`). Recorded limitation: `dfs/core/security.py::encrypt_file` still reads the whole file, so the encrypted branch still peaks at the archive's size. |
| NV-2 | [Put a total deadline on threat-intel exchanges](./archive/bound_total_http_deadline_20261025/) | bugfix | 6 | `MAX_EXCHANGE_SECONDS = 300.0` is checked at the top of every attempt and before every chunk read in `_read_capped`, so a 20 s socket timeout can no longer leave a drip-feed unbounded; the refusal names the ceiling in force. `http_get` and `http_post_json` take `deadline_s`, and six `intel` commands expose `--deadline`, refusing 0, negative, `inf` and `nan` with exit 2. Pinned by `tests/unit/test_core_http.py` and `tests/unit/test_intel_cli_commands.py`. |
| SPEC-2 | [Rewrite the rulebook's track-scaffolding rule for the registry that exists](./archive/the_rulebook_names_a_script_that_is_gone_20261025/) | refactor | 3 | Rule 8 is now written around the registry that exists, and its check matches the `tracks/<slug>/` link rather than the bare slug, so a track named only in prose no longer passes. The loop prints nothing against `conductor/tracks.md` and `missing: keep_evidence_copies_inside_the_case_20261025` against a copy with that row removed; `test -f scripts/scaffold_track.py` exits 1. |
| SPEC-3 | [Say five executive-seal tests, or name them](./archive/the_changelog_counts_five_executive_tests_as_six_20261025/) | refactor | 3 | Same change as `DIFF-9`: the entry names the five states and keeps the count; the five tests were counted on 2026-10-28 and all exist. |
| SPEC-4 | [Document `report integrity --check` in the shipped manual](./archive/the_manual_omits_the_gating_flag_20261025/) | refactor | 3 | `docs/USER_MANUAL.md:954` carries the `--check` invocation and its exit-code table, matching `dfs_headless_cli/report.py:454`: `verified` exits 0, `invalid` exits 2, anything else 1, with the verdict and an `advisory:` on stderr and nothing written or registered. Three cases run through `dfs report integrity --case-dir <case> --check` produced 0, 1 and 2 with the documented output, and the manifest still held one artifact afterwards. |
| SPEC-9 | [Show the case-record verdict in the executive report when there is no evidence chain](./archive/the_executive_report_hides_the_record_verdict_without_evidence_20261025/) | bugfix | 3 | `dfs/templates/executive_report.html` renders the `Chain of custody:` and `Case record:` badges beside the seal from `integrity.summary`, so an empty evidence chain no longer hides a record verdict; `test_the_executive_seal_carries_the_record_verdict_without_an_evidence_chain` pins the template. `dfs report generate --template executive` on an empty case with its first store event deleted exits 0 and writes a page with exactly one `Case record: unverified` badge beside `No Chain of Custody to Verify`. |
| SPEC-5 | [Quote the gate result the command produces today, or drop the transcript](./archive/the_documented_gate_totals_are_stale_20261025/) | refactor | 3 | The 3.12 gate ran green on 2026-10-28 — 2,189 passed, 4 skipped, 12 deselected, exit 0 — and `AGENTS.md`, `conductor/tech-stack.md` and the Rank 2 bullet in this file quote that figure beside the date instead of the 2026-10-20 transcript. The totals were dropped first because the gate itself was red (an access violation in `tests/gui`) and came back only once `tests/gui/conftest.py` began collecting Qt garbage on the event-loop thread. |
| SPEC-6 | [Classify every Python version the CI matrix proves](./archive/python_classifiers_must_match_the_ci_matrix_20261025/) | refactor | 3 | `pyproject.toml` classifies `Programming Language :: Python :: 3.12`, `3.13` and `3.14`, matching the three legs of the `python` matrix; `tests/unit/test_version_sync.py` passes and `tomllib` reads all three back. |
| PERF-1 | [Hash evidence off the GUI thread in the manifest viewer](./archive/hash_evidence_off_the_ui_thread_20261025/) | bugfix | 3 | `_compute_integrity_report` runs on a worker that never holds the dialog, `_deliver_integrity` collects it on a 25 ms timer, and `reject`/`closeEvent` join the thread; the five states keep a failed report's reason. A 2 GiB case: 8,366.6 ms to a blocked constructor before, 27.5 ms to a `checking` dialog after, the report landing 7,976 ms later. |
| PERF-2 | [Load the case manifest once per report, not four times](./archive/load_the_manifest_once_per_report_20261025/) | refactor | 3 | `build_report_context` loads the manifest once and passes it to `summarize_case_manifest`, `case_evidence_inventory` and `case_integrity_report` through their existing `_manifest`/`_inventory` parameters. On a seeded 2,000-artifact case: 4 manifest loads and 5714.4 ms became 1 and 4090.3 ms. Pinned by `tests/unit/test_case_reporting_optimization.py::test_build_report_context_loads_the_manifest_once`. |
| PERF-3 | [Hash each artifact once per bundle export](./archive/hash_evidence_once_per_bundle_20261025/) | refactor | 3 | `export_case_bundle` passes `integrity["artifacts"]` into `generate_case_chain_of_custody` as `_inventory`, so the chain reuses the inventory the export already holds. Measured on three 8 MiB artifacts: 6 `sha256_file` calls and 216.1 ms became 3 and 109.3 ms. Pinned by `tests/unit/test_case_reporting_optimization.py::test_bundle_export_hashes_each_artifact_once`. |
| PERF-4 | [Cap the result grid before it builds a widget per cell](./archive/cap_the_result_view_grid_20261025/) | refactor | 3 | `result_view` renders at most `_GRID_ROW_CAP = 500` rows, keeps every record in `_tabular_records` for the export, and shows `showing <shown> of <total> rows — export for all rows` when it truncates; `_on_filter_changed` searches all records, so a hit past the page is found. 50,000 rows offscreen: 23.6 s and 450,002 tree items before, 0.33 s and 4,503 after. Pinned by `tests/gui/test_result_view_payloads.py`. |
| PERF-5 | [Make the SQLite deep check opt-in](./archive/make_the_sqlite_integrity_check_opt_in_20261025/) | refactor | 3 | `analyze_sqlite(..., count_rows=False, deep=False)` reports the integrity check as not run unless `--deep` asks for the pragma, and reads counts from `sqlite_stat1`, marking them `not computed` when absent. On a 48.5 MB fixture the default fell from 246.4 ms to 74.9 ms; `--deep` costs 255.0 ms. Pinned by `tests/unit/test_forensics_sqlite_analyzer.py::test_the_default_analysis_runs_no_integrity_check_or_table_scan`. |
| PERF-6 | [Write the manifest without reloading it first](./archive/write_the_manifest_without_reloading_it_20261025/) | refactor | 3 | `CaseStore.deferred_snapshot()` writes once on the outermost exit, and `register_case_artifacts` is the batch entry point used by `dfs_headless_cli/_extract_all.py`; single registrations still write one snapshot each. Measured on a 2,000-artifact case with 200 new outputs: 17,475 ms and 200 snapshot writes before, 4,907 ms and 1 write through the batch call. Pinned by `tests/unit/test_manifest_write_batching.py`. |
| PERF-7 | [Cap the manifest viewer's artifact table](./archive/cap_the_manifest_viewer_table_20261025/) | refactor | 3 | `ARTIFACT_ROW_CAP = 500` bounds `_populate_artifacts`, which receives the already-filtered list, so `_filter_artifacts` still searches every artifact and the count reads `min(matches, cap) of <matches> matching (<total> total) artifact(s)`. Measured on a 5,000-artifact manifest: dialog construction 1,709.7 ms and 5,000 rows before, 139.8 ms and 500 rows after. Pinned by `tests/gui/test_manifest_viewer_integrity.py`. |
| PERF-8 | [Fetch one job with one query](./archive/fetch_one_job_with_one_query_20261025/) | refactor | 3 | `get_job` is one indexed row (`SELECT * FROM jobs WHERE job_id = ?`) mapped by `_job_from_row`, the helper `load_manifest` also uses, and it leaves the id counters untouched. Measured on a 5,000-artifact store: 81.1 ms and 4 statements before, 1.9 ms and 1 statement after. Pinned by `tests/unit/test_case_store_queries.py`. |
| PERF-9 | [Compare the record without re-serialising the whole manifest](./archive/compare_the_record_without_reserialising_it_20261025/) | refactor | 3 | `case_record_sync_status` no longer dumps or loads the store manifest: `_jsonable` walks the dataclasses into the shapes `json.loads` produced, keys through `_json_key`, and uses `str()` for a leaf JSON cannot carry — what `default=str` did. On 5,000 artifacts: 182.5 ms and 3 `json.dumps` calls before, 159.7 ms and 0 after. Pinned by `test_case_reporting_optimization.py`, which patches `json.dumps` to raise. |
| PERF-10 | [Fetch one runtime session with one query](./archive/fetch_one_runtime_session_with_one_query_20261025/) | refactor | 3 | `get_runtime_session` is one indexed row mapped by `_runtime_session_from_row`, which `load_manifest` also uses; `script_inventory_json` and `metadata_json` go through the same `_json_load`. Measured on the same 5,000-artifact case: 77.6 ms and 4 statements before, 1.9 ms and 1 after. |
| UI-1 | [Report the triage outcome from the stage results, not a fixed success](./archive/triage_reports_a_failed_run_as_completed_20261025/) | bugfix | 3 | `_on_all_completed` counts `ok=False` and unreached stages and renders the status from those counts: a run where nothing succeeded reports a failure count, a partly failed run names the stages that failed, and a cancelled run says so and writes no summary. The export button stays enabled in every outcome, so the summary of what did happen is still available. Pinned by `test_all_failed_stages_report_a_failure`, `test_partial_failure_names_the_failed_stage` and `test_a_cancelled_run_writes_no_summary` in `tests/gui/test_gui_enhancements.py`. |
| UI-2 | [Stop the acquisition when the triage dialog is closed](./archive/closing_triage_leaves_acquisition_running_20261025/) | bugfix | 3 | The worker checks `_is_cancelled` before each stage and before each engine call inside a stage; `closeEvent` and `reject` route through the same cancel path, and a cancelled run writes no `triage_summary_*.json`. The close path still calls `worker.wait(5000)` on the GUI thread, which the plan records as a bounded wait rather than the `finished`-signal handshake its risk preferred. Pinned by `tests/gui/test_gui_enhancements.py`. |
| UI-3 | [Register the triage summary it writes into the case](./archive/triage_summary_is_written_unregistered_20261025/) | bugfix | 3 | `kokertechdfs/ui/triage_wizard.py:432-438` registers the summary it writes through `register_case_artifact(..., category="triage-summary", source_command="gui.triage")`, so it reaches `case_manifest.json`; a registration failure is reported in the dialog rather than logged as a successful save, and a run with no case still writes the file without claiming it was filed. Pinned by `test_a_successful_run_registers_the_summary_in_the_case` and `test_a_registration_failure_is_reported_not_logged_as_saved`. |
| UI-4 | [Key the authorization record to the action that ran, not the current selection](./archive/auth_record_follows_the_selection_not_the_run_20261025/) | bugfix | 3 | The authorization record is built from the action dict captured for the dispatched run rather than from the current selection, so changing the selection mid-run cannot attribute the record to a different action. Pinned by `tests/gui/test_module_window_auth_record.py`: `test_the_record_names_the_action_that_ran_not_the_selection`. |
| UI-5 | [Make the result filter filter what the view actually shows](./archive/result_filter_does_not_filter_the_tree_20261025/) | bugfix | 3 | `ResultView._filter_tree_rows` hides tree rows whose own cells and children do not match, keeping a parent visible when the only match is beneath it, while the grid still filters in place for a short result. Once PERF-4 capped the rendered page, the filter searches every stored record. Pinned by `tests/gui/test_result_view_payloads.py::test_the_filter_hides_tree_rows_without_a_match` and `test_the_filter_searches_rows_beyond_the_rendered_page`. |
| UI-6 | [Tie each job row to its own run, not to its action id](./archive/concurrent_same_action_jobs_misattribute_20261025/) | bugfix | 3 | Each dispatch carries its own run id through `action_started`/`action_finished`, and the job map is keyed by it, so two runs of one action keep their own rows. Pinned by `test_two_runs_of_one_action_get_their_own_job_rows` in `tests/gui/test_main_window_job_runs.py`. |
| UI-7 | [Run device quick actions off the GUI thread](./archive/quick_actions_block_the_gui_thread_20261025/) | bugfix | 3 | Device quick actions run on the worker lane the module actions use, with the busy indicator set for their duration, so the event loop keeps running while one executes. Pinned by `tests/gui/test_main_window_job_runs.py::test_a_device_quick_action_does_not_block_the_event_loop`. |
| UI-8 | [Show the case-record verdict in the manifest viewer's integrity tab](./archive/manifest_viewer_hides_the_record_verdict_20261025/) | bugfix | 3 | The integrity badge reads `Chain of custody:` and `Case record:` from `integrity.summary`, falling back to the older `custody_chain.verification.status` shape and then to `unknown`, so a case with no report still renders. Entry-hash rows keep their own `Verified`/`Modified`/`Missing`/`Unreadable` vocabulary. Pinned by `tests/gui/test_manifest_viewer_integrity.py::test_the_integrity_tab_names_the_case_record_verdict`. |
| UI-9 | [Say the manifest is unreadable instead of rendering an empty case](./archive/corrupt_manifest_reads_as_an_empty_case_20261025/) | bugfix | 3 | `_load_manifest` keeps the reason in `_manifest_error`, sets `_integrity_state = "unreadable"` and skips the worker; the Artifacts and Jobs tabs read `Manifest unreadable — artifacts were not loaded.` and the Integrity tab prints the reason. A missing manifest still takes its own `not_loaded` path. Pinned by two tests in `tests/gui/test_manifest_viewer_integrity.py`. |
| UI-10 | [Confirm a reboot before the panel sends it](./archive/reboot_has_no_confirmation_20261025/) | bugfix | 3 | The device panel asks with `QMessageBox.question`, naming the serial and the target mode, and emits `quickActionTriggered` only on Yes; every other quick action still fires without a prompt. Pinned by `tests/gui/test_device_panel.py`: `test_a_reboot_asks_before_it_sends`. |
| REL-1 | [Bundle the lazy CLI groups in the engine-only spec too](./archive/the_engine_bundle_must_load_its_command_groups_20261025/) | bugfix | 3 | Same change as `DIFF-1`, from release mode. The frozen engine-only bundle in `dist/dfs` loads `extract` and `report generate` from the lazily imported groups (`--help` exits 0) and generated a report for a freshly initialised case, exit 0. |
| REL-3 | [Run cargo with --locked so the committed lockfile pins the build](./archive/the_rust_build_must_use_the_committed_lockfile_20261025/) | bugfix | 3 | `cargo clippy --workspace --all-targets --locked` and `cargo test --workspace --locked` in `ci.yml`; `cargo deny check` keeps no flag because it has none. Reproduced here: with the `hex` `[[package]]` removed from `Cargo.lock`, `cargo metadata --locked --offline` exits 101 with "cannot update the lock file … because --locked was passed to prevent this", and exits 0 once the lock is restored. |
| REL-6 | [Declare the engine as a dependency of the GUI package](./archive/the_gui_package_must_declare_the_engine_it_imports_20261025/) | bugfix | 3 | `kokertechdfs/pyproject.toml` declares `dfs>=1.2.0,<2.0`, pinned by `test_the_gui_package_declares_the_engine_it_imports`. The clean install found the wheel shipped no `kokertechdfs` package at all, so the manifest now declares `package-dir` and an explicit four-package list, guarded by `test_the_gui_wheel_ships_every_package_in_the_tree`. In `.venv-gui` one install pulled the engine and `import kokertechdfs.exports` exits 0; `--version` alone passes even without the engine. |
| REL-7 | [Name the setup step when the engine is missing](./archive/the_spec_must_name_its_setup_when_the_engine_is_missing_20261025/) | bugfix | 3 | `packaging/kokertechdfs.spec` wraps its `dfs_headless_cli.main` import in `try/except ImportError` and raises a `RuntimeError` naming `pip install -e .` and `maturin develop`, so a build without the engine stops with that sentence. `test_the_spec_names_the_setup_when_the_engine_is_missing` executes the block verbatim with `builtins.__import__` refusing `dfs_headless_cli`; `test_the_spec_guard_passes_with_the_engine_installed` runs it unmodified to prove the command table survives. |
| REL-8 | [Keep the 80% coverage floor in the config](./archive/the_coverage_floor_must_live_in_the_config_20261025/) | bugfix | 3 | `[tool.coverage.report] fail_under = 80` is the one place the floor lives; the duplicated `--cov-fail-under=80` left the `pytest` step on 2026-10-28. A 28.50% run with no flag still exits 1 with "FAIL Required test coverage of 80.0% not reached", so CI and a local run answer the same question. |
| REL-9 | [Stop the bundle build deleting unrelated dist/ artifacts](./archive/the_bundle_build_must_not_delete_release_wheels_20261025/) | bugfix | 3 | `clean_dist(root, outputs=("kokertechdfs",))` deletes only what the spec writes. `test_clean_dist_keeps_release_artifacts_beside_the_bundles` leaves a wheel and the sibling bundle in place; `test_clean_dist_removes_both_bundles_by_default` still removes a stale bundle, which the Risks section required. |
| REL-10 | [Budget the size of the delivered bundle](./archive/the_delivered_bundle_needs_a_size_budget_20261025/) | feature | 3 | `MAX_BUNDLE_BYTES` (1 GiB) and `bundle_footprint` in `scripts/check_footprint.py`, reporting `None` rather than `0` when the bundle is absent; `packaging`, `bundle` and `release` all run `--check`. Measured 2026-10-28: "Bundle footprint: 332.7 MiB (ceiling 1024.0 MiB)", no violation; `test_an_oversized_bundle_fails_the_budget` exercises the ceiling. |

### Archived 2026-10-24 (third scan)

Archived after re-checking each acceptance criterion against the live tree, and
against the interface a user drives where the criterion names one (the `dfs`
entry point for the CLI tracks, the offscreen GUI suite for the record verdict).
Execution order was 1 → 2 → 3 → 4 → 5 → 6: the three one-line verdict fixes
first because they are the cheapest way to stop the tool overstating, then the
input-bounding work, then the bundle-scope change that alters what a caller may
do.

| Rank | Track | Type | Findings | Phases | Verification record |
|------|-------|------|----------|--------|---------------------|
| 1 | [Passkey pull cleanup leaves device copies](./archive/passkey_pull_cleanup_leaves_device_copies_20261021/) | bugfix | F-1 | 1 | The removal runs in a `finally` around `devices.pull` and records `remove device temp copy` on the artifact's acquisition log, so a failed cleanup survives into `acquisition_errors`; a raising pull still removes the staged copy and still reports the pull failure, not the cleanup outcome; 7 tests. Device-side confirmation outstanding (see below). |
| 2 | [The record verdict must reach every surface](./archive/the_record_verdict_must_reach_every_surface_20261021/) | bugfix | F-2, F-5, F-8, F-9, F-11 | 2 | `report integrity --check` exits 0 / 1 / 2 for verified / empty / invalid with the advisory on stderr, writing and registering nothing; the text report prints `- Case record:` beside `- Custody chain:`; an empty inventory is `empty`, never `verified`; an export with no verification defaults to `unknown`; the GUI gains a `checking` state and reads the trail off the UI thread (switch measured 106 ms → 1.4 ms on a 5,000-record case); 9 GUI tests. |
| 3 | [Text-mined network evidence must not invent hosts](./archive/text_mined_network_evidence_must_not_invent_hosts_20261021/) | bugfix | F-4, F-6 | 2 | Two `qname=` lines with one `answer=` on a third yield no answer; `config.json`/`main.py`/`libfoo.so`/`AndroidManifest.xml` yield nothing while `example.test`/`www.example.com` still do; each `(query, answer)` pair is emitted once; 200 queries report `truncated` with `dropped_count: 50`, `query_count: 200` beside `returned_count: 150`. |
| 4 | [Untrusted inputs must be bounded](./archive/untrusted_inputs_must_be_bounded_20261021/) | bugfix | F-3 | 1 | `MAX_ENTRY_BYTES = 8 MiB` is enforced from the declared size before the read and bounded during it; a 9,437,209-byte entry is skipped with a `scan archive entry size cap` record naming entry, ceiling and size and status `failed` (was `empty`), while the control archive returns its match with status `ok`; the 500-file cap and its truncation record are unchanged. |
| 5 | [The audit trail shows what was written](./archive/the_audit_trail_shows_what_was_written_20261021/) | bugfix | F-7 | 1 | A bad line is an `unparsed` event with `timestamp_utc: None` and its 1-based line number; a directory or an undecodable log is `unreadable` with the error, not `ok` with `[]`; `unavailable` and `empty` are unchanged; one read serves the verdict, the events and the tail; 9 tests, paging unchanged. |
| 6 | [A case bundle must be self-contained](./archive/a_case_bundle_must_be_self_contained_20261021/) | refactor | F-10 | 1 | Registering a path outside the case root raises `ArtifactOutsideCaseError` naming both paths, before anything is hashed or written, and the manifest is unchanged; an outside path in a legacy manifest verifies as `external` and falls the custody and record verdicts to `unverified`; report outputs outside the case are written but not registered, and the CLI and TUI say so; 6 + 3 tests. |

#### Open limitations carried by the 2026-10-24 tracks

Each item is a manual checkpoint the track's own plan asked for. The automated
half of every phase was re-run on 2026-10-24 and is green; what is missing is
stated per track. Two of them — the desktop app's record verdict and the GUI
export surface — were performed on 2026-10-24 by driving the shipped app
offscreen, and their results are in the plan each track carries.

- **Rank 1** — the checkpoint needs a rooted device and a physical cable pull
  during `adb pull`, and neither exists here. The pull-raises and cleanup-raises
  cases are pinned by a fake device in `tests/unit/test_credentials_fido2.py`;
  no device has yet confirmed that `/sdcard/dfs-*` is empty after a real
  interrupted pull.
- **Rank 2 — performed 2026-10-24 offscreen; one residue item.** The shipped
  launcher was driven against a case restored from a throwaway `DFS_CONFIG`:
  `record checking…` → `record failed at #1` on a 2,000-record edited trail, and
  an A→B switch that returned in 0.9 ms showing `record checking…` then
  `record ok`, with no sample of A's verdict afterwards. The executive report for
  the same case shows `Chain of custody: verified` beside `Case record: invalid`
  on its `chain` tab. The residue this bullet used to carry — the *technical*
  template (the CLI default) reaching the record only as an advisory — **was
  closed on 2026-10-24**: the seal now renders the same two badges from
  `integrity.summary` that the executive tab reads, so a report whose trail no
  longer verifies shows `Case record: invalid` beside `Chain of custody:
  verified`. Pinned by `test_the_technical_report_carries_both_verdicts` in
  `tests/unit/test_record_verdict_surfaces.py`, which failed against the previous
  template. The heading followed on the same day: it now names the seal's own
  subject — `Artifact Hashes Verified`, `Artifact Hash Mismatch`,
  `No Artifact Hashes to Verify` for an empty inventory, and `Artifact Hashes
  Not Verified` when no integrity report was produced — so the case-level
  verdict lives only on the two badges. The executive seal followed on
  2026-10-25: it now reads `Chain of Custody Verified` / `Invalid` /
  `Unverified`, `No Chain of Custody to Verify` for an empty inventory and
  `Chain of Custody Not Verified` without an integrity report, instead of
  claiming forensic verification for the case. The technical pictogram followed
  with it — an empty or unchecked seal shows ➖/❔ on a muted seal rather than a
  green 🛡️. What remains: no human has judged any of these renderings by eye;
  the strings above were read from the live widgets and from a generated
  report, and the empty states from reports generated for a case with no
  artifacts.
- **Rank 3** — the probe ran against mined text, not a capture file, so no busy
  capture has been read end to end.
- **Rank 4** — the ceiling was proven on a synthetic 9,437,209-byte entry, not on
  a real APK whose `assets/` exceed 8 MiB per entry.
- **Rank 5** — no human opened a session whose log has a half-written line; the
  verdicts are pinned by the 9 tests.
- **Rank 6 — GUI half performed 2026-10-24; the note has no GUI surface; one
  defect found and fixed the same day.** Driving the shipped
  `ExportOrchestrator` against a real case: a result export writes inside the
  case and names the file, an outside `output_dir` is refused ("Export output
  directory must be inside the case directory"), and a bundle is written to
  `<case>/exports/bundle_<stamp>.zip`. The bundle banner read
  `Bundle exported: ` with no path, because
  `kokertechdfs.exports.export_case_bundle` promised an added `output` key, added
  none, and the engine returns `bundle_path` — so the Open Report button stayed
  disabled. **Fixed 2026-10-24**: the wrapper now sets `output` from
  `bundle_path`, pinned by `tests/unit/test_export_bundle_output.py` and
  `tests/gui/test_bundle_export_banner.py`, both failing against the previous
  wrapper. Still open, as a decision rather than a defect: the exported zip is
  not registered as an artifact, so a bundle export leaves the manifest
  unchanged. The zip sits inside the case, so registering it is possible;
  whether a bundle should appear in the inventory it packages is a
  manifest-semantics question this track did not settle. The note itself
  belongs to the TUI, which was then driven in a real console window (ConPTY's
  output pipe stayed empty here, so the child got its own console and was typed
  into with `WriteConsoleInputW`): `report.integrity` with `C:\tmp\integrity-out.json`
  printed `Integrity report saved to C:\tmp\integrity-out.json (outside the case;
  not registered as an artifact)`, the file was written, and the manifest still
  held only the capture artifact. Both halves of this checkpoint are now run.
- **All six** — CI has still never run: the repository has no remote, so every
  result above is a hand-run of the command the workflow names.

### Archived 2026-10-21 (second scan)

Archived after re-checking each acceptance criterion against the live tree.
**Execution order: 1 → 3 → 4 → 5 → 2 → 6 → 7.** Gates first (cheap, and they
guard every later change); integrity before any report work, because a report
built on a circular verdict encodes the defect; status-truthfulness before
exploit claims, since the exploit paths reuse the same result types; the bundle
before the UI, because the bundle is what the UI exports; parity last.

| Rank | Track | Type | Findings | Phases | Verification record |
|------|-------|------|----------|--------|---------------------|
| 1 | [Gates that measure nothing](./archive/gates_that_measure_nothing_20261020/) | refactor | F-13, F-14, F-15 | 2 | `--check-artifacts` exits 2 and says "inspected 0 artifacts" for an absent or empty path, with or without `--check`; the Windows job runs it after `uv build` (`ci.yml:209`); coverage measures `dfs_headless_cli/interactive.py` (81.85% against the 80% floor); `ty` covers `kokertechdfs` and all 50 diagnostics were fixed, not suppressed. |
| 2 | [Case bundle hardening](./archive/case_bundle_hardening_20261020/) | bugfix | F-4, F-17 | 2 | A job `logs_path` outside the case returns an empty tail and an error naming the workspace; the auth trail is hash-chained, an edited or deleted record fails at its index, a hashed record after a legacy line still fails at index 3, and with a case active the file is `<case>/logs/auth.jsonl`; 29 tests. |
| 3 | [Evidence integrity the report can defend](./archive/evidence_integrity_the_report_can_defend_20261020/) | bugfix | F-1, F-2, F-3 | 3 | Tampered case renders `1 invalid`, missing artifact `unverified`, untouched `0 verified`; one `sha256_file` definition (`dfs/core/hashing.py`); report stamp differs when only the conclusions differ (`a3c32767…` vs `dd387aed…`); one hash per artifact (0.382 s vs 0.777 s on a 128 MiB artifact). |
| 4 | [Truncation and failure must not read as empty](./archive/truncation_and_failure_must_not_read_as_empty_20261020/) | bugfix | F-5, F-6 | 2 | A capped secret scan reports `failed` naming the cap (was `empty`), its control archive still `empty`; a broken capture returns `status: failed` with the parser error, a well-formed one `ok`, a header-only one `empty`; both reach the executive report as a partial acquisition with the source named. |
| 5 | [Exploitation claims that match what happened](./archive/exploitation_claims_that_match_what_happened_20261020/) | bugfix | F-7, F-8, F-9 | 3 | A declined backup, failed pull, offline device and rejected `settings put` are failures (`success is False`); dry runs report `AccessLevel.NONE` with `dry_run` on the result and the authorization record, and the WPS CLI prints credentials from `result.pin`/`result.password` only on a real success; capabilities come from the catalogue (`--check` exit 0, 87 actions); 110 tests. |
| 6 | [The interface stops claiming](./archive/the_interface_stops_claiming_20261020/) | bugfix | F-10, F-11, F-12 | 3 | Flagging writes a registered `evidence-bookmark` artifact, refuses without a case, and the control is disabled with an accessible explanation; switching cases offers Discard/Cancel and Cancel closes nothing; a completed action with no rows says so, accessible name "Completed with no rows"; 11 tests. |
| 7 | [Surface parity for custody artifacts](./archive/surface_parity_for_custody_artifacts_20261020/) | bugfix | F-16 | 1 | `case.chain_of_custody` registers the txt, json and caller-supplied output paths as `chain-of-custody` artifacts, writes a document starting "Chain of Custody" for txt/md, and returns an error when registration fails; 13 tests. |

### Archived 2026-10-17 (first scan)

Archived after re-checking each acceptance criterion against the live tree.

| Rank | Track | Type | Findings | Phases | Verification record |
|------|-------|------|----------|--------|---------------------|
| 1 | [Fix docs layout and author the module reference](./archive/fix_docs_layout_and_author_the_module_reference_20261016/) | bugfix | F-1 | 3 | Both resolvers return existing files under `docs/`; the formerly-red GUI files exit 0; `-m "not gui"` selects none of `tests/gui/`; reference drift check exits 0 (15 modules / 118 actions when verified; 119 actions re-checked 2026-10-20). |
| 2 | [Add CI pipeline across Python, Rust and packaging](./archive/add_ci_pipeline_across_python_rust_and_packaging_20261016/) | feature | F-2, F-7 | 4 | Both workflows parse; every command CI runs was re-run by hand green (whole-tree pytest, ruff/format/ty, bandit, pip-audit, cargo fmt/clippy/test). |
| 3 | [Continuous fuzzing for the native parsers](./archive/continuous_fuzzing_for_the_native_parsers_20261016/) | feature | F-8 | 3 | Targets compile; 28 committed seeds across 5 targets; 21 `pcap.rs` tests, 4 corpus-replay tests and an 8-test corpus drift guard (`gen_fuzz_corpus.py --check`, wired into CI); scheduled job has no PR trigger. |
| 4 | [Wire the rate limiter into the ADB path](./archive/wire_the_rate_limiter_into_the_adb_path_20261016/) | bugfix | F-3 | 3 | Config keys reach the adb choke point; a refused call raises and spawns no process; async path uses `asyncio.to_thread`. |
| 5 | [Surface acquisition failures instead of reporting absence](./archive/surface_acquisition_failures_instead_of_reporting_absence_20261016/) | refactor | F-4 | 4 | Third outcome (`ok`/`empty`/`failed`) on every converted result; six cited sites converted; partial acquisitions rendered in the report. |
| 6 | [GUI docs-link failure feedback](./archive/gui_docs_link_failure_feedback_20261016/) | bugfix | F-9 | 2 | Failure reports the reason and keeps the link, with an accessible status line. |
| 7 | [Slim the delivered footprint](./archive/slim_the_delivered_footprint_20261016/) | refactor | F-6 | 3 | 100.8 MiB predecessor archive deleted on explicit instruction (contents recorded in `pre-merge-backup-manifest.txt`); source footprint budgeted and enforced at 40 MiB; symbol-file decision enforced. |
| 8 | [Reproducible frida bridge bundle](./archive/reproducible_frida_bridge_bundle_20261016/) | refactor | F-5 | 3 | Bundle pinned by sha256 with a provenance sidecar and an 8-step rebuild recipe; `--write` refuses an unversioned re-pin; 6 tests enforce it. |

#### Open limitations carried by the 2026-10-21 tracks

- **Rank 1** — CI has still never run: the repository has no remote, so every
  result above is a hand-run of the command the workflow calls.
- **Rank 2** — the authorization trail has no in-tree display or export
  surface, so its verdict (`AuthLogRead.status`/`broken_at`) is visible only to
  code that reads it; the plan records this as a deviation rather than wiring a
  new UI.
- **Rank 5** — the dry-run flag is recorded centrally in
  `action_policy.record_exploit_outcome` (plus the WPS CLI's own
  `record_operation`), not per CLI module as the plan worded it; the timeout
  regression is pinned on the ui-automation path only.
- **Rank 6** — nothing carried.
- **Rank 7** — nothing carried.

### Open limitations carried by the 2026-10-17 tracks

These were recorded by the tracks themselves, not new work items. Rank numbers
in this section belong to the first scan.

- **Rank 2** — all three were executed on 2026-10-17. `cargo deny check` exits 0
  (14 findings on the first run: 3 fixed, 12 documented ignores forced by
  `yara-x`'s pinned `wasmtime`/`zip`/`pyo3`); `uv build` produces the wheel and
  sdist and the footprint check passes on them. The **3.12 leg closed on
  2026-10-18**, when the `DevicePoller` teardown race was fixed by delivering
  results on the event-loop thread. Re-run 2026-10-20: green — 1,719 collected,
  1,718 passed, 1 skipped, 0 failed, exit 0 on 3.12.10
  (`python scripts/check_python_floor.py`, `-m "not integration"`). **Re-run
  2026-10-28: green again** — 2,189 passed, 4 skipped, 12 deselected on 3.12.10,
  exit 0, after the collector was moved onto the event-loop thread in
  `tests/gui/conftest.py`; the access violation it fixes is recorded in
  `AGENTS.md`. **Re-run 2026-11-08: green** — 2,472 passed, 4 skipped,
  12 deselected on 3.12.10, exit 0. `cargo deny
  check` is warning-free too: four dead `[licenses].allow` entries —
  `bzip2-1.0.6`, `MIT-0`, `CC0-1.0` and `MPL-2.0` — were removed on
  2026-10-20, and the twelve advisory ignores are unchanged.
- **Rank 3** — `cargo fuzz` can now *find* all five targets (`fuzz/Cargo.toml` was
  missing its `[workspace]` table), but Rust does not support
  `-Zsanitizer=address` on Windows-MSVC, so running a target needs Linux/WSL or
  the scheduled job; the 28-seed / 2,144-input replay remains the Windows
  evidence (128 mutants per in-memory seed × 16 seeds, 8 per file seed × 12).
- **Rank 5** — the three best-effort swallow sites are labelled rather than
  converted, because they cannot lose a record.
- **Rank 7** — resolved: the wheel was built and inspected (re-measured
  2026-10-20: 10,977,330 bytes / 10.5 MiB, 309 entries, 30.6 MiB unpacked, no
  `.pdb`, nothing over 100 MB) and `--check-artifacts` reports no local-only
  content.
- **Rank 8** — the Node toolchain is deferred to the recorded trigger (a
  frida-java-bridge security fix or a break against a new Frida release).

### Defects fixed after archiving

- `tests/gui/test_adb_setup_dialog.py` used to drop the last reference to a
  still-running `DiagnosticWorker`, which made Qt destroy a live `QThread` and
  abort the interpreter — a single-process `pytest tests/gui` died in the next
  file (exit 127). `stop_diagnostic_worker()` now joins the thread and retains a
  worker that will not stop; the whole GUI suite runs in one process
  (358 passed, re-measured 2026-10-20). Regression tests: `tests/gui/test_diagnostic_worker_lifecycle.py`.
