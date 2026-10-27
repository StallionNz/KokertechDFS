# Project Tracks

This file tracks all major development tracks for the project. Each track has its own detailed plan and specification in its respective folder under `conductor/tracks/` (active) or `conductor/archive/` (archived).

Three scan sets are recorded here. The eight tracks from the first Project X-Ray
scan (`SCAN_REPORT_Dfs_20261016.md`, §8.4) were archived on 2026-10-17, the seven
from the second scan (`SCAN_REPORT_Dfs_20261020.md`, §8.4) on 2026-10-21, and the
six from the third scan (`SCAN_REPORT_Dfs_20261021.md`, §9) on 2026-10-24. The
rank order was the execution order — the ranking is impact ÷ (effort × risk),
and the ordering rationale is in report §8.4.

**Sixty-nine tracks are active from the 2026-10-25 all-modes audit**
(`conductor/audits/AUDIT_Dfs_ALLMODES_20261025.md`). They carry no rank order,
because the audit's modes are separate axes and the finding standard forbids
reranking one axis against another; each section's own priority column is the
order within that mode.

---

## Active Tracks

Sixty-nine tracks, one per finding in the 2026-10-25 all-modes audit. Each
carries `spec.md`, `plan.md` and `metadata.json`. A plan's checkboxes are the
record of what has landed, and a ticked box names the test that pins it. As of 2026-10-28, 46 of the 69 plans are fully ticked; the rest carry a phase log
saying which boxes remain and why — work not started, a measurement not taken,
or a runner this repository does not have. Severity is the audit's, not a
priority order across modes.

Three root causes appear in two modes each. They stayed as separate tracks
because each mode's finding is its own claim, but they must land as one change:
`DIFF-1`/`REL-1` (the engine-only PyInstaller spec), `DIFF-10`/`REL-7` (the
spec's unexplained setup failure), and `DIFF-9`/`SPEC-3` (the changelog's
test count).

### diff mode — 10 tracks

| Finding | Track | Type | Severity |
|---|---|---|---|
| DIFF-1 | [Bundle the lazy CLI groups in the engine-only spec too](./tracks/bundle_lazy_cli_groups_in_engine_spec_20261025/) | bugfix | high |
| DIFF-2 | [Give a directory pull the same partial-then-publish rule](./tracks/publish_directory_pulls_atomically_20261025/) | bugfix | medium |
| DIFF-3 | [Keep the private evidence copy inside the case, not the system temp directory](./tracks/keep_evidence_copies_inside_the_case_20261025/) | refactor | medium |
| DIFF-4 | [Do not turn an arbitrary directory into a case store when a scope is created](./tracks/refuse_a_scope_outside_a_case_20261025/) | bugfix | medium |
| DIFF-5 | [Say the trail write failed instead of "Unexpected error"](./tracks/name_a_failed_audit_trail_write_20261025/) | bugfix | medium |
| DIFF-6 | [Record an operation in the case even when its scope came from another manager](./tracks/record_operations_for_unknown_scopes_20261025/) | bugfix | medium |
| DIFF-7 | [Do not claim a deauthentication that never ran](./tracks/reject_a_non_positive_capture_window_20261025/) | bugfix | low |
| DIFF-8 | [Remove the partial when publishing fails](./tracks/discard_the_partial_when_publish_fails_20261025/) | bugfix | low |
| DIFF-9 | [Correct the executive-seal test count in the changelog](./tracks/correct_the_executive_seal_test_count_20261025/) | docs | low |
| DIFF-10 | [Fail the bundle build with a named message when the engine is missing](./tracks/name_the_missing_engine_in_the_bundle_build_20261025/) | refactor | low |

### repo mode — 10 tracks

| Finding | Track | Type | Severity |
|---|---|---|---|
| REPO-1 | [Stop reporting a failed wallet lookup as an address with no funds](./tracks/wallet_lookup_failure_must_not_look_unfunded_20261025/) | bugfix | medium |
| REPO-2 | [Stop asserting a root requirement when the provider query merely found nothing](./tracks/unrooted_fallback_must_not_report_root_required_for_an_empty_provider_20261025/) | bugfix | medium |
| REPO-3 | [Stop resetting an indicator's first_seen on every feed sync](./tracks/feed_sync_must_not_reset_first_seen_20261025/) | bugfix | medium |
| REPO-4 | [Report a missing column instead of silently selecting NULL for it](./tracks/missing_columns_must_not_be_silent_nulls_20261025/) | bugfix | medium |
| REPO-5 | [Report a capped SQLite analysis as truncated](./tracks/sqlite_analysis_must_report_truncation_20261025/) | bugfix | medium |
| REPO-6 | [Stop holding the HTTP rate-limit lock while sleeping](./tracks/rate_limit_must_not_hold_the_lock_across_sleep_20261025/) | bugfix | medium |
| REPO-7 | [Stop inventing first_seen for indicators taken from a feed snapshot](./tracks/feed_records_must_not_invent_first_seen_20261025/) | bugfix | low |
| REPO-8 | [Report a TAXII parse failure instead of mining the broken body as text](./tracks/parse_failure_must_not_fall_back_to_text_mining_20261025/) | bugfix | low |
| REPO-9 | [Do not promote a child whose parent fell outside the chain cap to a root](./tracks/chain_cap_must_not_promote_children_to_roots_20261025/) | bugfix | low |
| REPO-10 | [Stop stat-ing the whole HTTP cache directory on every cache write](./tracks/cache_eviction_must_not_scan_on_every_write_20261025/) | refactor | low |

### security mode — 10 tracks

| Finding | Track | Type | Severity |
|---|---|---|---|
| SEC-1 | [Quote for the su -c wrapper, not only for a bare shell](./tracks/quote_for_the_su_wrapper_20261025/) | bugfix | medium |
| SEC-2 | [Write the snapshot key with owner-only permissions](./tracks/restrict_snapshot_key_permissions_20261025/) | bugfix | medium |
| SEC-3 | [Redact secret-bearing CLI options before they are logged](./tracks/redact_secret_cli_params_20261025/) | bugfix | medium |
| SEC-4 | [Cap the response body the threat-intel client reads](./tracks/cap_http_response_body_20261025/) | bugfix | medium |
| SEC-5 | [Bound the number of archive members, not only their bytes](./tracks/cap_archive_member_count_20261025/) | bugfix | medium |
| SEC-6 | [Reject Windows device names and trailing dots in archive members](./tracks/reject_windows_device_names_20261025/) | bugfix | low |
| SEC-7 | [Create the HTTP cache key with its final mode, not chmod after](./tracks/create_http_cache_key_exclusively_20261025/) | bugfix | low |
| SEC-8 | [Stream the unencrypted snapshot instead of reading it whole](./tracks/stream_unencrypted_snapshot_20261025/) | refactor | low |
| NV-1 | [Render manifest text as plain text in the viewer](./tracks/render_manifest_text_plain_20261025/) | bugfix | needs validation |
| NV-2 | [Put a total deadline on threat-intel exchanges](./tracks/bound_total_http_deadline_20261025/) | bugfix | medium |

### spec mode — 9 tracks

| Finding | Track | Type | Axis | Severity |
|---|---|---|---|---|
| SPEC-1 | [Tick the archived acceptance criteria, or move the open ones to limitations](./tracks/archived_specs_must_show_which_criteria_were_met_20261025/) | refactor | standards | low |
| SPEC-2 | [Rewrite the rulebook's track-scaffolding rule for the registry that exists](./tracks/the_rulebook_names_a_script_that_is_gone_20261025/) | refactor | standards | low |
| SPEC-3 | [Say five executive-seal tests, or name them](./tracks/the_changelog_counts_five_executive_tests_as_six_20261025/) | refactor | standards | info |
| SPEC-4 | [Document `report integrity --check` in the shipped manual](./tracks/the_manual_omits_the_gating_flag_20261025/) | refactor | standards | low |
| SPEC-5 | [Quote the gate result the command produces today, or drop the transcript](./tracks/the_documented_gate_totals_are_stale_20261025/) | refactor | standards | info |
| SPEC-6 | [Classify every Python version the CI matrix proves](./tracks/python_classifiers_must_match_the_ci_matrix_20261025/) | refactor | spec | low |
| SPEC-7 | [State the DNS adjacency rule in the docstring the spec names](./tracks/dns_adjacency_rule_belongs_in_the_named_docstring_20261025/) | refactor | spec | low |
| SPEC-8 | [Give `report integrity --check` one meaning for exit 1, or document both](./tracks/one_meaning_for_the_integrity_check_exit_status_20261025/) | refactor | spec | low |
| SPEC-9 | [Show the case-record verdict in the executive report when there is no evidence chain](./tracks/the_executive_report_hides_the_record_verdict_without_evidence_20261025/) | bugfix | spec | medium |

### perf mode — 10 tracks

Every perf track is blocked on a measurement: none of these costs was measured,
so each plan opens with a Measure phase and no speed-up is claimed.

| Finding | Track | Type | Severity |
|---|---|---|---|
| PERF-1 | [Hash evidence off the GUI thread in the manifest viewer](./tracks/hash_evidence_off_the_ui_thread_20261025/) | bugfix | high |
| PERF-2 | [Load the case manifest once per report, not four times](./tracks/load_the_manifest_once_per_report_20261025/) | refactor | medium |
| PERF-3 | [Hash each artifact once per bundle export](./tracks/hash_evidence_once_per_bundle_20261025/) | refactor | medium |
| PERF-4 | [Cap the result grid before it builds a widget per cell](./tracks/cap_the_result_view_grid_20261025/) | refactor | medium |
| PERF-5 | [Make the SQLite deep check opt-in](./tracks/make_the_sqlite_integrity_check_opt_in_20261025/) | refactor | medium |
| PERF-6 | [Write the manifest without reloading it first](./tracks/write_the_manifest_without_reloading_it_20261025/) | refactor | medium |
| PERF-7 | [Cap the manifest viewer's artifact table](./tracks/cap_the_manifest_viewer_table_20261025/) | refactor | medium |
| PERF-8 | [Fetch one job with one query](./tracks/fetch_one_job_with_one_query_20261025/) | refactor | low |
| PERF-9 | [Compare the record without re-serialising the whole manifest](./tracks/compare_the_record_without_reserialising_it_20261025/) | refactor | medium |
| PERF-10 | [Fetch one runtime session with one query](./tracks/fetch_one_runtime_session_with_one_query_20261025/) | refactor | low |

### ui mode — 10 tracks

Reviewed statically: no window was opened, so visual, contrast and screen-reader
claims are not part of these tracks.

| Finding | Track | Type | Severity |
|---|---|---|---|
| UI-1 | [Report the triage outcome from the stage results, not a fixed success](./tracks/triage_reports_a_failed_run_as_completed_20261025/) | bugfix | high |
| UI-2 | [Stop the acquisition when the triage dialog is closed](./tracks/closing_triage_leaves_acquisition_running_20261025/) | bugfix | medium |
| UI-3 | [Register the triage summary it writes into the case](./tracks/triage_summary_is_written_unregistered_20261025/) | bugfix | medium |
| UI-4 | [Key the authorization record to the action that ran, not the current selection](./tracks/auth_record_follows_the_selection_not_the_run_20261025/) | bugfix | medium |
| UI-5 | [Make the result filter filter what the view actually shows](./tracks/result_filter_does_not_filter_the_tree_20261025/) | bugfix | medium |
| UI-6 | [Tie each job row to its own run, not to its action id](./tracks/concurrent_same_action_jobs_misattribute_20261025/) | bugfix | medium |
| UI-7 | [Run device quick actions off the GUI thread](./tracks/quick_actions_block_the_gui_thread_20261025/) | bugfix | medium |
| UI-8 | [Show the case-record verdict in the manifest viewer's integrity tab](./tracks/manifest_viewer_hides_the_record_verdict_20261025/) | bugfix | medium |
| UI-9 | [Say the manifest is unreadable instead of rendering an empty case](./tracks/corrupt_manifest_reads_as_an_empty_case_20261025/) | bugfix | medium |
| UI-10 | [Confirm a reboot before the panel sends it](./tracks/reboot_has_no_confirmation_20261025/) | bugfix | medium |

### release mode — 10 tracks

The release gate in the audit is `ship with conditions`: REL-1 and REL-2 are the
conditions.

| Finding | Track | Type | Severity |
|---|---|---|---|
| REL-1 | [Bundle the lazy CLI groups in the engine-only spec too](./tracks/the_engine_bundle_must_load_its_command_groups_20261025/) | bugfix | high |
| REL-2 | [Build and start the frozen bundle in CI](./tracks/the_shipped_bundle_must_be_built_and_started_by_the_gate_20261025/) | feature | high |
| REL-3 | [Run cargo with --locked so the committed lockfile pins the build](./tracks/the_rust_build_must_use_the_committed_lockfile_20261025/) | bugfix | medium |
| REL-4 | [Produce a checksummed release artifact from a tag](./tracks/a_release_must_ship_a_verifiable_artifact_20261025/) | feature | medium |
| REL-5 | [Install the built wheel and run its entry point](./tracks/the_built_wheel_must_be_installed_and_run_20261025/) | feature | medium |
| REL-6 | [Declare the engine as a dependency of the GUI package](./tracks/the_gui_package_must_declare_the_engine_it_imports_20261025/) | bugfix | medium |
| REL-7 | [Name the setup step when the engine is missing](./tracks/the_spec_must_name_its_setup_when_the_engine_is_missing_20261025/) | bugfix | low |
| REL-8 | [Keep the 80% coverage floor in the config](./tracks/the_coverage_floor_must_live_in_the_config_20261025/) | bugfix | low |
| REL-9 | [Stop the bundle build deleting unrelated dist/ artifacts](./tracks/the_bundle_build_must_not_delete_release_wheels_20261025/) | bugfix | low |
| REL-10 | [Budget the size of the delivered bundle](./tracks/the_delivered_bundle_needs_a_size_budget_20261025/) | feature | low |

---

## Archived Tracks

The spec, phase log, and `metadata.json` (including any limitation the track
recorded) travel with the directory.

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
  2026-10-28: red** — the same command under 3.12.10 dies with an access
  violation in `tests/gui` (green under 3.14 with the same PySide6), so the 3.12
  leg has reopened and no total is current until it is fixed. `cargo deny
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
