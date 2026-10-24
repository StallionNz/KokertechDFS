# Project Tracks

This file tracks all major development tracks for the project. Each track has its own detailed plan and specification in its respective folder under `conductor/tracks/` (active) or `conductor/archive/` (archived).

Three scan sets are recorded here. The eight tracks from the first Project X-Ray
scan (`SCAN_REPORT_Dfs_20261016.md`, §8.4) were archived on 2026-10-17, the seven
from the second scan (`SCAN_REPORT_Dfs_20261020.md`, §8.4) on 2026-10-21, and the
six from the third scan (`SCAN_REPORT_Dfs_20261021.md`, §9) on 2026-10-24. **No
track is active.** The rank order was the execution order — the ranking is
impact ÷ (effort × risk), and the ordering rationale is in report §8.4.

---

## Active Tracks

None. The six third-scan tracks were archived on 2026-10-24 after every
acceptance criterion was re-checked against the live tree and, where a criterion
is about a surface, against that surface. Each track's re-check is its
`## Closure record (2026-10-24)` in the plan.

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
  (`python scripts/check_python_floor.py`, `-m "not integration"`). `cargo deny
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
