# Project Tracks

This file tracks all major development tracks for the project. Each track has its own detailed plan and specification in its respective folder under `conductor/tracks/` (active) or `conductor/archive/` (archived).

All eight tracks below were derived from the Project X-Ray scan report
(`SCAN_REPORT_Dfs_20261016.md`, §8.4 ranked options and §9 handoff). **The rank
order is the execution order** — the ranking is impact ÷ (effort × risk), and the
ordering rationale is in report §8.4.

---

## Active Tracks

*(None. The §8.4 set is complete — every track is archived and verified below.)*

---

## Archived Tracks

Archived 2026-10-17 after re-checking each acceptance criterion against the live
tree. The spec, phase log, and `metadata.json` (including any limitation the
track recorded) travel with the directory.

| Rank | Track | Type | Findings | Phases | Verification record |
|------|-------|------|----------|--------|---------------------|
| 1 | [Fix docs layout and author the module reference](./conductor/archive/fix_docs_layout_and_author_the_module_reference_20261016/) | bugfix | F-1 | 3 | Both resolvers return existing files under `docs/`; the formerly-red GUI files exit 0; `-m "not gui"` selects none of `tests/gui/`; reference drift check exits 0 (15 modules / 118 actions when verified; 119 actions re-checked 2026-10-20). |
| 2 | [Add CI pipeline across Python, Rust and packaging](./conductor/archive/add_ci_pipeline_across_python_rust_and_packaging_20261016/) | feature | F-2, F-7 | 4 | Both workflows parse; every command CI runs was re-run by hand green (whole-tree pytest, ruff/format/ty, bandit, pip-audit, cargo fmt/clippy/test). |
| 3 | [Continuous fuzzing for the native parsers](./conductor/archive/continuous_fuzzing_for_the_native_parsers_20261016/) | feature | F-8 | 3 | Targets compile; 28 committed seeds across 5 targets; 21 `pcap.rs` tests, 4 corpus-replay tests and an 8-test corpus drift guard (`gen_fuzz_corpus.py --check`, wired into CI); scheduled job has no PR trigger. |
| 4 | [Wire the rate limiter into the ADB path](./conductor/archive/wire_the_rate_limiter_into_the_adb_path_20261016/) | bugfix | F-3 | 3 | Config keys reach the adb choke point; a refused call raises and spawns no process; async path uses `asyncio.to_thread`. |
| 5 | [Surface acquisition failures instead of reporting absence](./conductor/archive/surface_acquisition_failures_instead_of_reporting_absence_20261016/) | refactor | F-4 | 4 | Third outcome (`ok`/`empty`/`failed`) on every converted result; six cited sites converted; partial acquisitions rendered in the report. |
| 6 | [GUI docs-link failure feedback](./conductor/archive/gui_docs_link_failure_feedback_20261016/) | bugfix | F-9 | 2 | Failure reports the reason and keeps the link, with an accessible status line. |
| 7 | [Slim the delivered footprint](./conductor/archive/slim_the_delivered_footprint_20261016/) | refactor | F-6 | 3 | 100.8 MiB predecessor archive deleted on explicit instruction (contents recorded in `pre-merge-backup-manifest.txt`); source footprint budgeted and enforced at 40 MiB; symbol-file decision enforced. |
| 8 | [Reproducible frida bridge bundle](./conductor/archive/reproducible_frida_bridge_bundle_20261016/) | refactor | F-5 | 3 | Bundle pinned by sha256 with a provenance sidecar and an 8-step rebuild recipe; `--write` refuses an unversioned re-pin; 6 tests enforce it. |

### Open limitations carried by these tracks

These were recorded by the tracks themselves, not new work items:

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
