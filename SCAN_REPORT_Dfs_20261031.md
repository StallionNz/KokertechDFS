# Project X-Ray Scan Report — Dfs

| | |
|---|---|
| **Project** | `C:/Projects/Dfs` — KokertechDFS, an offline Android forensics and security workstation |
| **Scan date** | 2026-10-31 |
| **Git state** | `98efb7b` on `main`, clean tree, **no remote configured** |
| **Scanner** | project-xray-deep-scan-triscale-audit — `xray_sweep.py` v1.1.0 (schema `xray-sweep/1`), file set `tracked` |
| **Raw artifacts** | `_xray_scan/inventory.json`, `_xray_scan/digest.md`, `_xray_scan/files.tsv` |
| **Scales run** | macro _(whole tree)_ · micro _(every file)_ · pico _(character level)_ |
| **Passes run** | A critique · B persona critiques (5) · C synthesis |
| **Conductor** | installed — `conductor/product.md`, `tech-stack.md`, `tracks.md` (7 open tracks, 62 archived from the 2026-10-25 audit) |

---

## 0. How to read this report

- **Findings** are tagged: `[improved]` existing behaviour made better · `[upgraded]`
  same capability raised to a materially better tier · `[new feature]` capability that
  does not exist · `[UI/GUI/UX/GUX]` interface layer (visuals / desktop shell / flow and
  accessibility / generative-adaptive layer).
- Every finding carries `evidence (file:line)`, `consequence`, `confidence`,
  `impact/effort/risk` and a `verify with` command. A finding without evidence was
  removed, not softened.
- **Coverage is stated, not implied.** §2 says exactly which files were read
  semantically and which were only profiled mechanically.
- Score meanings — **impact** 1 (marginal) to 5 (users blocked or data at risk);
  **effort** 1 (hours) to 5 (weeks); **risk** 1 (isolated, reversible) to 5 (touches
  core behaviour or user data).

---

## 1. Executive summary

| # | Finding | Tag | Impact | Effort | Confidence |
|---|---|---|---|---|---|
| 1 | A forensics artifact file that fails to parse is dropped exactly as if it were absent, so a corrupt SMS export reads as "this device had no SMS" | `[improved]` | 4 | 2 | high |
| 2 | Three device quick actions (Shot, Logcat, Reboot) dispatch action ids no handler implements, and the failure banner erases itself in 3 s | `[UI/GUI/UX/GUX]` | 4 | 2 | high |
| 3 | `dfs exploit … --output` writes 18 kinds of result into a case and registers none of them, so a bundle export omits them | `[improved]` | 4 | 2 | high |
| 4 | A case's `-wal` is parsed as frames without its magic, version or checksums, so a non-WAL file becomes "reported transactions" | `[improved]` | 4 | 2 | high |
| 5 | A corrupt `case_manifest.json` produces a timeline with zero events, and one corrupt payload aborts the whole report | `[improved]` | 4 | 2 | high |
| 6 | Four caps (ALEAPP 500 rows, carve `max_matches`, undated 20, HTTP 200/120) are reported as if they were counts | `[improved]` | 3 | 2 | high |
| 7 | The report's evidence inventory table stops at 100 rows, and the "Download CSV" button scrapes that same truncated page | `[improved]` | 3 | 1 | high |
| 8 | Simulated or failed device actions are recorded as real ones: GATT returns simulated services, MITM reports RUNNING when iptables failed, a failed deauth reads as sent, `adb backup` succeeds without a file | `[improved]` | 4 | 2 | high |
| 9 | `dfs intel reputation` reports a failed provider lookup as `combined_score: 0` — the failure-as-clean-score defect the repo fixed for wallets and provider queries, twice over | `[improved]` | 3 | 2 | high |
| 10 | `case sync-custody` replaces the case's custody log with the current process's transfers, and re-registers it with a smaller entry count | `[improved]` | 3 | 2 | high |

**The one thing to fix first:** the forensics artifact registry's failure-as-absence
(F-1) — because it is the property this product exists to guarantee (rule 4 of
`AGENTS.md`), it silently removes evidence from every parse, and the fix is a status
channel the other parsers in this tree already have.

---

## 2. Coverage ledger

Reported straight from the sweep, never estimated.

| Tier | Meaning | Files | Bytes | Semantic reading |
|---|---|---|---|---|
| 1 | authored source | 764 | 6.0 MB | see below |
| 2 | docs, config, tests, generated text | 359 | 3.2 MB | docs and manifests read; the 39 old scan/audit reports sampled |
| 3 | binary, vendored, oversized | 36 | 1.1 MB | inventory only |
| — | **total walked** | **1,159** | **10.3 MB** | |

- Characters profiled character-by-character: **9,619,595** across **236,086** lines.
- Bulk trees content-skipped: **none** (`bulk_dirs` is empty). Every tracked byte the
  scanner could read was read. `kokertechdfs/build/` and `dist/` exist on disk but are
  untracked and therefore outside the file set.
- **Files read in full during this scan:** about **110** of the 764 Tier-1
  files — six delegated module passes (engine core, forensics, exploitation/network/
  APK/credentials, CLI+scripts+packaging, GUI, Rust) plus this agent's own verification
  reads. Each delegated pass named the files it opened and the ones it skipped; §4.2
  records where those gaps were.
- **Files profiled mechanically only:** the remaining ~654 Tier-1 files.
- **Not covered at all, and why:** `dfs/modules/security/`, `dfs/modules/runtime/` and
  `dfs/core/{config,logging,metrics,health,rate_limiter,execution_policy}.py` received a
  pattern grep, not a read. `scripts/Dfs.psm1` (619 lines) and the four other PowerShell
  files received **no** semantic pass — the fifth front end is the one no module owner
  was assigned. `uv.lock` (641 KB) was inventoried, not audited. No fuzz target was run.

---

## 3. Macro scan

### 3.1 Shape and architecture

One Python engine (`dfs/`, 243 files / 2.4 MB) with a Rust native extension
(`dfs-core/`, 57 files, PyO3, 52 registered `#[pyfunction]`s matching 52 stub entries in
`dfs/dfs_core.pyi`), and **four front ends over it**: a PySide6 desktop app
(`kokertechdfs/`, 58 files / 1.6 MB), a Ratatui TUI (`dfs-tui/`, 93 files), a Click
headless CLI (`dfs_headless_cli/`, 64 files / 836 KB) and a PowerShell module
(`scripts/Dfs.psm1`, 619 lines). Language mix: Python 635 files / 5.0 MB, markdown 228 /
1.4 MB, Rust 116 / 872 KB. Generated surfaces are large and all guarded: `uv.lock`
641 KB, the frida bridge preamble 474 KB, `dfs_headless_cli/action_field_specs.py`
4,913 lines, `dfs/templates/technical_report.html` 58 KB.

The mass is where the risk is: `conductor/` (304 files, 1.1 MB) is process record, not
product; `tests/` (277 files, 1.8 MB) is larger than the engine's authored Python; and
`dfs/modules/reporting/` plus `dfs/templates/` carry more bytes than any single
extraction module.

Two dead files sit in the shipped template directory: `dfs/templates/technical.html`
and `executive.html` are 12–13 KB copies dated 2026-09-19, superseded by
`technical_report.html` (2026-10-25) and `executive_report.html` (2026-10-28).
`html_report.py:1609-1612` maps the *names* `technical.html`/`executive` onto the
`*_report.html` files, so neither old file is ever loaded — but both are still bundled
by `packaging/dfs.spec:67`, and `technical.html:234` still carries the stale
100-row inventory loop that §6 F-6 fixes in the live template.

### 3.2 Dependencies and build

`maturin.toml` + `pyproject.toml` (Python ≥3.12, classifiers for 3.12/3.13/3.14 —
matching the three CI legs), `dfs-core/Cargo.toml`, `dfs-tui/Cargo.toml`, a committed
`Cargo.lock` and `uv.lock`. Both PyInstaller specs refuse to build without the engine
and without `docs/`, and both import the lazy CLI command table explicitly. Footprint
budget is enforced (`MAX_BUNDLE_BYTES`, 1 GiB; last measured 332.7 MiB).

**The artifact in `dist/` is from another tree.** `scripts/check_bundle_version.py`
exits **1** on this checkout:

```
bundle version: dist\dfs\dfs.exe reports KokertechDFS v1.3.0 / engine dfs v1.3.0, not v1.4.0 from pyproject.toml
bundle version: dist\kokertechdfs\dfs.exe reports … v1.3.0 … not v1.4.0
2 of 2 executable(s) disagree with pyproject.toml v1.4.0.
```

`scripts/agent_doctor.py:44` reports that same bundle as `[ok] bundle present, 3.2
day(s) old`, because staleness is `STALE_AFTER_SECONDS = 60 * 60` against file mtime,
never the version the exe prints. So the session-start instrument green-lights what the
release gate rejects, and anyone running `dist\dfs\dfs.exe` exercises 1.3.0 while
reading 1.4.0's source. CI cannot see it: its bundle job freezes from HEAD, so it only
ever compares a fresh exe to a fresh pyproject.

### 3.3 Tests and CI

**2,346 tests collected across 267 files; the full run exits 0** in the project venv
(3.14.0) on 2026-10-31, with two skips. `.github/workflows/ci.yml` is 532 lines over
five jobs — `python` (3.12/3.13/3.14 matrix: ruff check, ruff format, `ty check`,
bandit at high severity, pip-audit, pytest with the 80 % floor), `rust` (fmt, clippy,
test, deny), `windows`, `packaging` (docs guard, citation guard, generated-file
`--check` guards for the module reference, field specs, capability catalog and frida
bridge), and the bundle job, which builds and starts the windowed exe. Every gate I
checked is load-bearing; there is no `continue-on-error` on a gating step.

The mechanical test-gap signal is **202 source files whose name appears nowhere in a
test path**. Read it as a starting point, not a verdict: the engine's tests import
through `dfs.core.case`'s public API, so `_case_artifacts.py`, `_case_jobs.py` and
`_case_runtime.py` all appear "untested" while their behaviour is pinned indirectly —
and those are precisely the three modules where §6 F-1/F-7/F-15 found defects. The
signal's first entries (`dfs-core/fuzz/fuzz_targets/*.rs`) are fuzz harnesses, which the
fuzzer exercises and pytest never will.

### 3.4 Documentation and repo hygiene

`README.md` (481 lines), `docs/USER_MANUAL.md` (1,405 lines), `docs/MODULES_REFERENCE.md`
(494), `docs/RELEASING.md`, `CHANGELOG.md` (131 KB, 1,908 lines) and 304 files of
conductor record. The written record is unusually strong for a project this size; the
two instruments that keep it honest both passed today (`check_doc_paths.py`, and
`check_agent_assets.py` against the machine-local skills).

Hygiene findings, all small: the README's version badge (`README.md:9`) still says
**1.3.0** against `pyproject.toml:7`'s 1.4.0, and nothing checks it —
`dfs/core/version.py:46` compares pyproject, `dfs-core/Cargo.toml` and
`dfs/__init__.py`, not the badge. `kokertechdfs/build/` is an untracked stale copy of
the package (0 tracked files) sitting in the working tree. `.agents/` is gitignored, so
a clean checkout gets the audit that repaired the x-ray skill but not the repaired
skill.

### 3.5 Security posture

**23 potential credential sites**, values never captured. Verified by hand: all 23 are
one of four harmless shapes — a test fixture that deliberately contains a key shape
(`tests/unit/test_apk_secrets*.py`, `test_bluetooth_*_paths.py`), a detection pattern in
the scanner itself (`dfs/modules/apk/_code_signals.py:104`, `gatt.py:95`), prose in a
historical report (`SCAN_REPORT_Dfs_*.md`, `conductor/audits/*.md`), or changelog text
describing a fixed leak (`CHANGELOG.md:1055`). **No live secret.** The scanner's
placeholder suppression and its path/line/pattern-only record both hold.

Input bounding is in good shape on the paths this pass read: archive member count and
per-entry byte ceilings, path validation that refuses Windows device names and trailing
dots/spaces, `O_EXCL` cache keys at `0o600`, a streamed snapshot, a 32 MiB response
ceiling and a 300 s total exchange deadline. The gaps found are not about bounds — they
are about actions and parses reporting something they did not do (§6 F-8, F-12).

---

## 4. Micro scan — every file

### 4.1 Per-area findings

#### Area: `dfs/` — engine core (243 files)

| File | Lines | Finding | Tag | Impact |
|---|---|---|---|---|
| `dfs/core/_case_store.py` | 1,065 | `verify_event_chain` anchors only on the first row's `previous_hash is None`; deleting the newest rows still returns `verified`, though the docstring names a deleted row as detectable (F-8) | `[improved]` | 3 |
| `dfs/core/_case_runtime.py` | 1,065→ | runtime session detail reads the whole JSONL (`:124`) to serve a 50-event page, re-reading it on every cursor step (F-15) | `[upgraded]` | 3 |
| `dfs/core/_case_jobs.py` | — | an unparsable job-log line is presented as an `info` event stamped now, and a directory at the log path is `status="empty"`; `_case_runtime.py:168-181` was fixed to the opposite rule | `[improved]` | 3 |
| `dfs/core/custody.py` | 274 | the custody ledger is a module-global list, so `case sync-custody` writes only this process's transfers over the file (F-7) | `[improved]` | 3 |
| `dfs/core/version.py` | 60 | reads and rewrites `dfs-core/Cargo.toml` and `dfs/__init__.py` in text mode, so a Windows `sync` converts both tracked files to CRLF; the README badge is not checked | `[improved]` | 1 |

#### Area: `dfs/modules/forensics/` (25 files)

| File | Lines | Finding | Tag | Impact |
|---|---|---|---|---|
| `_artifact_registry.py` | 257 | `_records_for_spec` returns `[]` on any parse error and `iter_registered_artifacts` skips an empty list, so a corrupt artifact is indistinguishable from an absent one (F-1) | `[improved]` | 4 |
| `recovery.py` | 434 | `_wal_frames` trusts the main database's page size and never checks the WAL's magic, version or per-frame checksums (F-2); a headerless database is refused before its sidecars are read, without a `summary` (F-3) | `[improved]` | 4 |
| `timeline.py` | 631 | a manifest read failure yields an empty source list (F-5); `_undated_rows_for_family` stops at 20 rows and the count reports that sample (`:340`, `:261`) (F-6) | `[improved]` | 4 |
| `carving.py` | 273 | stops at `max_matches` with no cap flag, and reports byte totals from the main file while the sidecars it also scans are excluded (F-6) | `[improved]` | 3 |
| `aleapp_compat.py` | 295 | `LIMIT 500` becomes `record_count`, and a table that cannot be read is dropped rather than named (F-6) | `[improved]` | 3 |
| `_timeline_helpers.py` | 231 | catches six exception classes around `load_case_manifest` and returns `[]`, losing the reason (F-5) | `[improved]` | 4 |

#### Area: `dfs/modules/` — exploitation, network, APK, credentials, wallet (2.4 MB)

| File | Lines | Finding | Tag | Impact |
|---|---|---|---|---|
| `exploitation/bluetooth/gatt.py` | — | `connect` returns `success=True` and `discover_services` returns `self._get_simulated_services()` when `bleak` is missing (F-12) | `[improved]` | 4 |
| `exploitation/hotspot/mitm.py` | 340 | `start()` discards `_enable_ip_forwarding()` and `_configure_iptables()`, then sets `RUNNING` and `success=True`; the iptables helper returns `True` unless an exception is raised, so a non-zero exit reads as configured (F-12) | `[improved]` | 4 |
| `exploitation/wifi/handshake.py` | 571 | `self._send_deauth(...)` returns a bool that is discarded, and `deauth_sent` is set `True` unconditionally (F-12) | `[improved]` | 3 |
| `exploitation/usb/backup.py` | 552 | `create_backup` reports `success=True, backup_file=<path>` whenever adb exits 0, never statting the file (F-12) | `[improved]` | 3 |
| `dfs/modules/apk/static_analysis.py` | 392 | findings are emitted only for an explicitly declared `allowBackup`/`usesCleartextTraffic`, so Android's vulnerable defaults produce no finding (F-13) | `[improved]` | 3 |
| `network/_pcap_http.py` | 139 | `extract_http_requests` returns `requests[:200]` and `extract_http_responses` `responses[:120]`, with no total or truncation flag (F-6) | `[improved]` | 2 |
| `reporting/context.py` | 1,118 | a registered artifact that cannot be read returns `None` and vanishes from the report with no line saying so | `[improved]` | 2 |

#### Area: `dfs_headless_cli/` (64 files)

| File | Lines | Finding | Tag | Impact |
|---|---|---|---|---|
| `exploit/*` (9 modules) | — | 18 `write_json(output, …)` sites and **zero** `register_case_artifact` calls in the package; every sibling group registers (F-9) | `[improved]` | 4 |
| `actions/registry.py` | 692 | an authorization refusal returns `ActionResult(ok=False)` before `record_exploit_outcome`, so a blocked attempt leaves no record (F-10) | `[improved]` | 3 |
| `intel.py` | 571 | a failed provider lookup is stored in a side key while `combined_score` stays 0; the same block is duplicated in `interactive.py:272-311` (F-11) | `[improved]` | 3 |
| `_case_cli_core.py` | — | `sync-custody` writes `[list_entries()]` over `logs/custody_log.json` and re-registers it with a smaller `entry_count` (F-7) | `[improved]` | 3 |
| `forensics.py`, `intel.py` | — | an `--output` outside `--case-dir` is written and then fails at registration, while `report.py:130` documents the graceful path and exits 0 | `[improved]` | 2 |

#### Area: `kokertechdfs/` (58 files)

| File | Lines | Finding | Tag | Impact |
|---|---|---|---|---|
| `ui/main_window.py` | 1,7xx | Shot/Logcat/Reboot dispatch `device.screenshot`/`device.logcat`/`device.reboot`; the action table has only `device.connect/info/list/shell`, so every press fails, shows a 3 s banner, and registers no job row (F-17) | `[UI/GUI/UX/GUX]` | 4 |
| `ui/module_window.py` | 608 | `closeEvent` calls `_scheduler.shutdown()` on the GUI thread (2 s grace + 8 s escalated wait per lane), and quit and case switch take the same path (F-18) | `[UI/GUI/UX/GUX]` | 3 |
| `ui/triage_wizard.py` | 386 | `_stop_worker` discards the result of `worker.wait(5000)` and the worker is parented to the dialog, so a slow stage can outlive its parent (F-19) | `[UI/GUI/UX/GUX]` | 4 |
| `ui/export_orchestrator.py` | 222 | bundle and report export run in the button's slot, hashing every artifact and deflating the ZIP on the GUI thread (F-20) | `[UI/GUI/UX/GUX]` | 3 |
| `bridge.py` | 266 | `AppContext` builds `AdbClient` with no `rate_limiter`, and the mixin's throttle is a no-op when it is `None` — the configured device rate limit is inert in the GUI only | `[improved]` | 3 |

#### Area: `dfs-tui/` and `dfs-core/` (Rust, 116 files)

| File | Lines | Finding | Tag | Impact |
|---|---|---|---|---|
| `dfs-tui/src/app/results/forensics_context.rs` | 79 | prints `SQLite tables: N` and `Timeline events: N` without reading `truncated`/`hidden_count`/`total_event_count`; the Python callback and the fragment branch were both updated, this one was not (F-14) | `[upgraded]` | 3 |
| `dfs-tui/src/lib.rs` | 139 | `restore_terminal` runs only after `run_app` returns (and `?`s on failure), so a panic leaves the shell in raw mode; the test named for the property is an empty body whose comment claims integration coverage that does not exist | `[improved]` | 2 |
| `dfs-core/src/pcap.rs` | 1,0xx | `let mut link_type = 1;` stands when a pcapng has no Interface Description Block, so packets are decoded as Ethernet and invented endpoints are reported from a `status: "ok"` parse | `[improved]` | 3 |
| `dfs-core/src/exploit/wps.rs` | 258 | `MAX_PIN = 99_999_999` while the refusal message says "between 1 and 10,000,000" | `[improved]` | 1 |
| `dfs-core/src/yara_scan.rs` | — | four `RwLock` unwraps poison the rule cache for the life of the process after one panic | `[improved]` | 2 |

#### Area: `scripts/`, `packaging/`, `.github/` (31 files)

| File | Lines | Finding | Tag | Impact |
|---|---|---|---|---|
| `scripts/check_doc_paths.py` | 223 | accepts a backwards citation range: only `first < 1` and `last > total` are rejected, so a `900-3` range against a 10-line file passes the guard | `[improved]` | 2 |
| `packaging/dfs.spec` | 149 | refuses to build without `docs/` and then makes `dfs/templates` optional (`:67-68`), so a tree missing the templates builds and fails on the first `report generate` | `[improved]` | 2 |
| `scripts/agent_doctor.py` | 274 | staleness is mtime-based (`:44`), so a bundle from a different version is reported `ok` (see §3.2) | `[improved]` | 3 |

#### Area: `conductor/`, `docs/`, root (333 files)

No code finding in the 304 conductor files beyond the one written claim §7 persona E
raises: `conductor/archive/sqlite_analysis_must_report_truncation_20261025/plan.md`
says the TUI panel now answers `showing 200 of 205`, and it does not. The 39 root-level
or `conductor/audits/` scan reports are history and were not re-audited; §8.5 records
why re-proposing their findings would be wrong.

### 4.2 Files with no findings

The six delegated passes named these as read without a finding: `dfs/core/case.py`,
`_case_models.py`, `_case_common.py`, `hashing.py`, `serialize.py`, `sqlite_io.py`,
`path_safety.py`, `cleanup.py`, `exceptions.py`, `security.py`, `acquisition.py`,
`http.py`; `dfs/modules/forensics/{correlation,artifacts,snapshot}.py` and all six
`parsers/`; `dfs/modules/exploitation/{action_policy,authorization}.py`,
`wifi/wps.py`, `credentials/{keystore,pin}.py`, `extraction/_provider_query.py`,
`apk/_archive_reads.py`, `apk/decompile.py`'s manifest parse; `dfs_headless_cli/main.py`,
`report.py`, `_tui_callback_forensics.py`, `_tui_callback_report.py`,
`_tui_callback_helpers.py`; `.github/workflows/ci.yml`; `kokertechdfs/ui/record_verifier.py`,
`device_poller.py`, `result_view.py`, `status_bar.py`; and the Rust↔stub contract, whose
52/52 match held on name, arity and argument order.

The gaps those passes declared are the coverage limits in §2, not silence: the
least-read areas are `dfs/modules/security/`, `dfs/modules/runtime/`, the PowerShell
module, the GUI dialogs other than the six read, and `dfs-core`'s
`bruteforce/crypto/correlation/gesture/intel/network/sqlite_bulk` modules.

### 4.3 Mechanical signals worth acting on

- **Test-gap signal:** 202 source files named nowhere in a test path. Highest-value
  first, read with the caveat in §3.3: `dfs/core/_case_artifacts.py`,
  `_case_jobs.py`, `_case_runtime.py`, `plugin_loader.py`, `device_targeting.py`,
  `dfs/modules/forensics/_timeline_helpers.py`. The first three are where F-1, F-7 and
  F-15 live — the signal agreed with the reading pass, which is the most useful thing it
  can do.
- **Duplicate content:** 1 group, ~169 B — fourteen 13-byte `__init__.py` files. Nothing
  to merge; the sweep's full-file hashing means nothing was hidden by the old 2 MB cap
  (0 files unhashed, 0 over the cap).
- **Marker debt:** WARNING ×35, BUG ×8, NOTE ×6, FIXME ×5, TODO ×4, HACK ×4, XXX ×2,
  SAFETY ×2, OPTIMIZE ×1, REFACTOR ×1, DEPRECATED ×1. The top sites are inside previous
  scan reports (`SCAN_REPORT_Dfs_20261016.md:184`, `:403`) and the generated frida bridge
  (`java-bridge-preamble.js:9491`), so the live count in authored source is roughly a
  dozen. Nothing in the list corresponds to a finding below; the actionable items
  arrived through reading, not through markers.

---

## 5. Pico scan — characters, symbols, numbers

### 5.1 Character-level anomalies

| Category | Files | Interpretation |
|---|---|---|
| Invisible / bidi codepoints | 0 | nothing hiding code from review |
| Homoglyphs in identifiers | 0 | no Cyrillic/Greek look-alikes |
| Smart quotes / NBSP / dashes in source | 217 in code, 181 in prose | **verified: all em dashes.** `grep -P` for U+2018/2019/201C/201D/00A0 over `dfs/`, `dfs-core/`, `dfs-tui/`, `dfs_headless_cli/`, `kokertechdfs/`, `scripts/` returns **0 files**. No compared string, regex or shell command contains a curly quote or NBSP |
| Mixed or CRLF-only line endings | 0 mixed, 129 CRLF-only | the code subset is 25 files: 15 `.py`, 5 `.js`, 4 `.ps1`, 1 `.toml`. No `.py` or `.rs` file is mixed. See below |
| BOM | 0 | — |
| Missing final newline | 9 | includes `scripts/Dfs.psm1` and `dfs/templates/technical_report.html`; harmless to the readers, visible in every diff |
| Trailing whitespace | 6 | 3 lines in `README.md`, 11 in the report templates, 1 in `Install-DfsModule.ps1` |
| Mixed tab and space indentation | 1 | the generated frida bridge (5 tab lines of 9,912); do not hand-edit |
| Generated / minified | 98 | includes 39 stored audit/scan reports and the frida bridge; the genuine generated set (`action_field_specs.py`, `action_capability_catalog.py`) is guarded by `--check` in CI |
| Undecodable | 1 | `tests/fixtures/wifi/eapol_4way.cap` — a binary capture fixture, intentional |
| Empty files | 2 | `tests/__init__.py`, and `dfs-core/fuzz/corpus/ipv4_header/empty.bin` (an intentional corpus entry) |

The CRLF cluster is worth one sentence more than the table allows: `dfs_headless_cli/exploit/*.py`
(six modules), `dfs/__init__.py`, `dfs/core/adb.py` and six test files are CRLF-only.
`dfs/core/version.py:21-29` explains two of them — it reads and rewrites
`dfs-core/Cargo.toml` and `dfs/__init__.py` with text-mode I/O, so `python -m dfs.core.version sync`
on Windows converts both tracked files to CRLF and turns the next commit into a
whole-file diff. The other thirteen came from an editor and carry no functional risk.

### 5.2 Symbol-level findings

- **Two copies of one scoring rule.** `dfs_headless_cli/intel.py:507-564` and
  `interactive.py:272-311` implement the same VirusTotal/OSV aggregation, including the
  same `combined_score = 0` default. F-11 has to be fixed twice or the rule has to move
  into one function.
- **Dead code that reads as a feature.** `StatusBar.set_busy` (`kokertechdfs/ui/status_bar.py:224`)
  has no caller in `kokertechdfs/` — only `tests/gui/test_launch.py` calls it. The busy
  indicator the class documents cannot appear during a real operation, which is what
  makes F-17's silent failure worse.
- **Two never-loaded templates.** `dfs/templates/{executive,technical}.html` (§3.1): the
  loader maps names to `*_report.html`, so editing the old pair changes nothing and
  shipping it ships a decoy.
- **A test whose body is a comment.** `dfs-tui/src/lib.rs:116-121`:
  `fn test_restore_terminal_idempotent()` with no assertion, justified by a comment
  claiming integration coverage; `dfs-tui/` has no `tests/` directory. `cargo test`
  counts it as passed.
- **One string compared against two types.** `dfs/modules/apk/static_analysis.py:54,64` tests
  `in {"true", True}` — the mixed set is a symptom of `decompile.py` returning either a
  coerced bool or `None`, and it is the same `None` that F-13 shows is
  indistinguishable from "declared false".

### 5.3 Number-level findings

- **`99_999_999` vs "10,000,000".** `dfs-core/src/exploit/wps.rs:6` sets
  `MAX_PIN = 99_999_999`; `:54` refuses with "max_pin must be between 1 and
  10,000,000". The sentence is wrong by an order of magnitude, and the function it
  guards can materialise 10 M PIN strings.
- **Caps that read as counts.** `LIMIT 500` (`aleapp_compat.py:131`), `[:200]`/`[:120]`
  (`_pcap_http.py:59,84`), `>= 20` (`timeline.py:340`), `[:100]` in both live report
  templates (`technical_report.html:265`, `executive_report.html:533`). Five constants,
  one root cause: the number is published and the ceiling is not (F-6, F-7).
- **Two time units in one shutdown path.** `workers.py:76-77` waits 2,000 ms then
  8,000 ms per lane, while `triage_wizard.py:479` waits 5,000 ms and ignores the result.
  Both are milliseconds, neither is named in the UI, and together they explain why
  close and quit can stall for ten seconds and still destroy a thread.
- **A 3,000 ms banner for a failure.** `main_window.py:990` gives a dead quick action
  three seconds on screen, then the status bar is empty again — shorter than the time it
  takes to look from the phone back to the screen.

---

## 6. Pass A — comprehensive critique

#### [improved]

#### F-1: A parse failure is recorded as absent evidence
- **Evidence:** `dfs/modules/forensics/_artifact_registry.py:177` — `_records_for_spec` catches `(OSError, UnicodeError, ValueError, TypeError, ParseError, json.JSONDecodeError)` and returns `[]`; `:100` then does `if not records: continue`, and `_load_json` returning `None` (`:148`) takes the same path.
- **Consequence:** a truncated `sms.json`, an SMS database exported as invalid XML, or an accounts file with one bad byte each disappear from `ForensicsParseReport.artifacts`. `artifact_count` then reads as "this device had no SMS" — the single confusion this product exists to prevent. The 40-item protobuf/app-data caps (`:144`) and the 1 MB skip (`:216`) are likewise unrecorded.
- **Confidence:** high — the swallow and the `continue` are both visible, and the CLI prints the resulting count without qualification.
- **Impact / Effort / Risk:** 4 / 2 / 2
- **Proposed change:** give the registry a per-file result (`ok` / `empty` / `failed` + `error`), carry `failed_files` and `truncated_scan` into `summary`, and report the item caps the way `recovery.py` reports `fragment_cap_reached`.
- **Verify with:** a fixture with a truncated `sms.json` beside a valid `contacts.json`; assert `summary["failed_files"]` names it — `pytest tests/unit/test_forensics_artifact_registry.py -q` (new).
- **Conductor track:** `forensics_parse_failures_must_not_read_as_absent` (bugfix)

#### F-2: A WAL is trusted without its own header or checksums
- **Evidence:** `dfs/modules/forensics/recovery.py:452-461` — `_wal_frames` reads 32 header bytes and uses only `header[8:12]`, and even that is second choice: `frame_page_size = page_size or int.from_bytes(header[8:12], "big")` prefers the main database's page size. Bytes 0–4 (`0x377f0682`/`0x83`), the format version at 4–8, and each frame's checksum pair are never checked.
- **Consequence:** any 32-byte-prefixed file named `<db>-wal` — a stale WAL from another database, a text file, a torn frame — is parsed as frames and reported as `wal_transaction_count` / `wal_committed_transaction_count`. The tool asserts transactions it never observed; the WAL's own page-size field, the one fact that survives a zeroed database header, is ignored.
- **Confidence:** high — no test feeds a non-WAL sidecar; the conformance suite only uses real WALs.
- **Impact / Effort / Risk:** 4 / 2 / 2
- **Proposed change:** validate the magic and version, take the page size from the WAL header when the database header is unreadable, verify each frame's checksum against the running pair, and stop the walk at the first failure with `wal_parse_stopped_at_frame` / `wal_rejected_frames`.
- **Verify with:** a fixture WAL with a valid header plus one corrupted frame; assert earlier frames are reported and the rejected one is named — `pytest tests/unit/test_forensics_recovery.py -q`.
- **Conductor track:** `read_the_wal_before_trusting_it` (bugfix)

#### F-3: A headerless database is refused before its sidecars are read
- **Evidence:** `dfs/modules/forensics/recovery.py:117-119` — `if page_size <= 0: return {"path": …, "error": "Not a SQLite database", "fragments": []}`. This precedes `_recovery_sources`, so the `-wal` and `-journal` beside the file are never opened, and the returned dict has no `summary`, unlike every other return path (`:186-198`).
- **Consequence:** the case sidecars exist for — a hard-stopped or partially overwritten database whose first 100 bytes are gone while the WAL still holds every page — is reported as "not a SQLite database" with nothing recovered. A caller reading `result["summary"]` gets a `KeyError` on the one path that needs the clearest answer. `_sqlite_page_size` also accepts any 16-bit value, so a header byte pair of `0x0003` yields `page_size == 3` and nonsense page arithmetic instead of the same named refusal.
- **Confidence:** high.
- **Impact / Effort / Risk:** 3 / 1 / 2
- **Proposed change:** fall back to the WAL header's page size, report `header_unreadable: true` with the sidecar scan, return the full shape on every path, and reject a page size outside the powers of two in [512, 65536].
- **Verify with:** a fixture with a zeroed page 1 and a valid `-wal`; assert fragments are recovered and `summary["header_unreadable"]` is true.
- **Conductor track:** `read_the_wal_before_trusting_it` (bugfix)

#### F-4: A timeline that cannot read its sources reports no activity
- **Evidence:** `dfs/modules/forensics/_timeline_helpers.py:143` — `discover_case_timeline_sources` catches `(FileNotFoundError, OSError, TypeError, ValueError, KeyError, json.JSONDecodeError)` around `load_case_manifest` and returns `[]`; `timeline.py:201` lets a per-artifact `JSONDecodeError` from `load_json_payload` escape and abort the report.
- **Consequence:** `dfs forensics timeline --case-dir <case>` on a case whose manifest is corrupt returns `event_count: 0` with an empty `sources` list, indistinguishable from a case that genuinely holds no dated artifacts — while one corrupt artifact payload destroys the report entirely instead of being named as a failed source.
- **Confidence:** high.
- **Impact / Effort / Risk:** 4 / 2 / 2
- **Proposed change:** return `(sources, error)` and put `manifest_error` in the report; give each source row a `status` (`ok`/`empty`/`failed` + `error`) and catch the payload decode per source.
- **Verify with:** `build_timeline_report` over a case with a truncated manifest; assert the failure is in `summary` and one bad payload does not zero the others — `pytest tests/unit/test_forensics_timeline.py -q`.
- **Conductor track:** `timeline_must_name_a_failed_source` (bugfix)

#### F-5: Four caps are published as counts
- **Evidence:** `dfs/modules/forensics/aleapp_compat.py:131` (`LIMIT 500`) with `:116` (`"record_count": len(normalized)`); `dfs/modules/forensics/carving.py:85` (`if len(carved) >= max_matches: break`) with `:91-110` (no cap flag), and `:87-89` taking byte totals from the main reader while `_scan_sources` also reads the sidecars; `dfs/modules/forensics/timeline.py:340` (`if len(out) >= 20: break`) reported as `undated_item_count` at `:261`; `dfs/modules/network/_pcap_http.py:59,84`.
- **Consequence:** ALEAPP's 600-row table is a 500-row artifact with `record_count: 500`; a carved image with thousands of JPEGs says `carved_count: 50`; a source with 25 undated records says 20 and `undated_truncated: false`; an HTTP analysis says 200 requests. Each is a truncation presented as completeness, and the two analyses beside them in this module — recovery and SQLite — already report `fragment_cap_reached` and `truncated`/`hidden_count`.
- **Confidence:** high — `recovery.py:131-141` is the pattern that exists, and the timeline docstring at `timeline.py:167` claims the count is true.
- **Impact / Effort / Risk:** 3 / 2 / 1
- **Proposed change:** probe one row past each cap, return `<cap>`, `truncated`/`cap_reached` and `hidden_count`, print `showing N of M` where the CLI or TUI renders it, and compute carving's byte totals with `_evidence_totals`.
- **Verify with:** one test per cap: a 600-row ALEAPP table, a two-JPEG fixture at `max_matches=1`, 25 undated records, a 250-request capture — `pytest tests/unit -k "aleapp or carving or timeline or pcap" -q`.
- **Conductor track:** `disclose_every_forensics_cap` (bugfix)

#### F-6: The evidence inventory stops at 100 rows and the CSV copies the truncation
- **Evidence:** `dfs/templates/technical_report.html:247` (heading "Evidence Inventory Log (first 100 entries)"), `:265` (`{% for item in evidence_inventory[:100] %}`), `:250` (`downloadCsv('evidence-inventory')`); the same at `executive_report.html:505,533,507`. The CSV builder scrapes the rendered table (`technical_report.html:717-718`), not the report context.
- **Consequence:** a 3,000-artifact case produces a page and a CSV that stop at 100 rows. Nothing states a total or the omission, and the heading's "first 100" is a fixed string. An examiner who copies the CSV into an exhibit list hands over 100 rows of a 3,000-artifact case, and the manifest is the only witness to the difference.
- **Confidence:** high — the cap and the DOM-scraping export are both in the template, and `evidence_inventory` in the context holds every artifact.
- **Impact / Effort / Risk:** 3 / 1 / 1
- **Proposed change:** render `showing {{ evidence_inventory[:100]|length }} of {{ evidence_inventory|length }}`, export the CSV from the full context rather than the DOM, and pin it with a 101-artifact report.
- **Verify with:** `pytest tests/unit/test_reporting_html.py -q` with a case of 101 artifacts; assert the sentence and the row count.
- **Conductor track:** `disclose_every_forensics_cap` (bugfix)

#### F-7: `sync-custody` replaces the custody log with one process's transfers
- **Evidence:** `dfs/core/custody.py:32` (`_entries: list[CustodyEntry] = []`), `dfs_headless_cli/_case_cli_core.py:115-119` — `entries = [dataclasses.asdict(entry) for entry in cli.list_entries()]`, written over `case_dir/logs/custody_log.json` and registered with `metadata={"entry_count": len(entries)}`.
- **Consequence:** each `case sync-custody` in a new process replaces the file with only that process's pulls and pushes, then *updates* the same artifact with a smaller count. Earlier transfers disappear while the case still presents a chain-of-custody artifact, and the artifact's own metadata records the new, smaller number as if it were the whole record.
- **Confidence:** high.
- **Impact / Effort / Risk:** 3 / 2 / 2
- **Proposed change:** merge into the existing file keyed by `(serial, remote_path, sha256, timestamp_utc)`, or write one file per run and register each; never replace a custody artifact in place.
- **Verify with:** two runs in separate processes, assert the file holds both entries — `pytest tests/unit/test_custody_ledger.py -q` (new).
- **Conductor track:** `keep_the_custody_log_across_runs` (bugfix)

#### F-8: The event chain verifies after its newest events are deleted
- **Evidence:** `dfs/core/_case_store.py:86-99` — `verify_event_chain` accepts `previous_hash is None` for the first row and compares each subsequent row to its predecessor; nothing compares the final hash or the row count to an expectation. The docstring at `:74` says the chain makes "a deleted or edited row detectable".
- **Consequence:** `DELETE FROM events WHERE event_id = (SELECT MAX(event_id) …)` — deleting the record of the most recent action, the likeliest tamper — still yields `{"status": "verified"}`, and the report publishes a checked claim it has not checked. The chain head is computed and printed (`:103`, `report.py:193`) but never compared to anything.
- **Confidence:** high — the loop is fully visible; the only deletion test removes `MIN(event_id)`.
- **Impact / Effort / Risk:** 3 / 1 / 1
- **Proposed change:** narrow the claim first — say the chain detects an edited row or a deletion *from the middle*, and say plainly that a tail deletion is not detected. Then decide whether an anchor outside the case is required (F-16).
- **Verify with:** delete the maximum `event_id` from a fixture store and assert the verdict and the docstring agree — `pytest tests/unit/test_case_event_chain.py -q`.
- **Conductor track:** `narrow_the_event_chain_claim` (refactor)

#### F-9: Exploit results inside a case are never registered
- **Evidence:** 18 `write_json(output, result.to_dict())` sites under `dfs_headless_cli/exploit/` — `dfs_headless_cli/exploit/__init__.py:247`, `dfs_headless_cli/exploit/wifi.py:71,181,415,509,606`, `dfs_headless_cli/exploit/bluetooth.py:77,185,271,525`, `dfs_headless_cli/exploit/hotspot.py:113,201,290`, `dfs_headless_cli/exploit/adb_tcp.py:75,179,256`, `dfs_headless_cli/exploit/usb.py:105,363`, `dfs_headless_cli/exploit/zeroclick.py:71,389` — and **zero** `register_case_artifact` calls in the package, while `apk.py`, `network.py`, `security.py`, `crypto_wallet.py`, `intel.py` and `forensics.py` all register. `carving.py:186-187,307-308` writes carved files into `--output-dir` that `forensics.py:714` does not register either.
- **Consequence:** `dfs exploit --case-dir X wifi rogue-ap … --output` writes the only record of a high-risk action inside the case, but `case_manifest.json` never hashes it and `export_case_bundle` — which walks the manifest — does not carry it. The authorization event names the operation, not the bytes, so nothing can later prove what that file was.
- **Confidence:** high — the absence is package-wide and every sibling group has the call.
- **Impact / Effort / Risk:** 4 / 2 / 2
- **Proposed change:** one `_register_exploit_output(case_dir, output, category, source_command)` helper called after each write, or a single hook in `ScopeCaseCommand.invoke`; register each carve entry as `forensics-carve-file`.
- **Verify with:** `dfs exploit wifi rogue-ap --case-dir <case> --dry-run` then assert the written JSON's path is in the manifest — `pytest tests/unit/test_artifact_registration_scope.py -q` plus the new case.
- **Conductor track:** `exploit_outputs_must_be_registered` (bugfix)

#### F-10: A refused exploitation attempt leaves no record
- **Evidence:** `dfs_headless_cli/actions/registry.py:288-291` — `refusal = authorize_exploit_action(...)`, then `return ActionResult(ok=False, error=refusal)`; `record_exploit_outcome` runs only after a handler returns (`:298`). `dfs_headless_cli/exploit/__init__.py:204-206` raises a `ClickException` on denial, also before any write.
- **Consequence:** "this operator attempted a HIGH-risk action against this target and was refused because lab mode was off" is exactly the event an audit trail exists to capture, and it survives only in stderr and the process log. An examiner reading the case cannot tell a quiet session from a blocked one.
- **Confidence:** high — both call sites read; `record_operation` is the only writer and takes `success=`.
- **Impact / Effort / Risk:** 3 / 2 / 1
- **Proposed change:** write the refusal to the operator/authorization trail (not the case's event chain — see §8.2), keyed to the scope and action id, and have the case reference that trail.
- **Verify with:** dispatch without lab mode and assert one refusal record exists — `pytest tests/unit/test_exploit_case_audit.py -q`.
- **Conductor track:** `record_a_refused_exploitation_attempt` (bugfix)

#### F-11: A failed reputation lookup is reported as a clean score
- **Evidence:** `dfs_headless_cli/intel.py:507` (`combined_score = 0`), `:523`/`:545` (errors stashed as `virustotal_error`/`osv_error`), `:547` (`payload["combined_score"] = combined_score`); the same block in `interactive.py:272-311`, ending at `:311`.
- **Consequence:** every provider call is wrapped in `except Exception`, the error becomes a side key, and the command exits 0 with a score of 0. A script or examiner reading the headline number cannot distinguish "VirusTotal says clean" from "VirusTotal was never reached" — the defect fixed for wallet lookups (`WalletLookup.status`) and provider queries (`ProviderQuery.failed`), still present twice on this surface.
- **Confidence:** high.
- **Impact / Effort / Risk:** 3 / 2 / 2
- **Proposed change:** add `"status": "ok"|"partial"|"failed"` and `"errors": {provider: message}` next to `combined_score`, and fail the command when every requested lookup failed; move the aggregation into one function so the two copies cannot diverge again.
- **Verify with:** stub `file_report` to raise and assert `status == "failed"` and a non-zero exit — `pytest tests/unit/test_intel_cli_commands.py -q`.
- **Conductor track:** `a_failed_lookup_is_not_a_clean_score` (bugfix)

#### F-12: Four actions report a success they did not achieve
- **Evidence:** `dfs/modules/exploitation/bluetooth/gatt.py:199` (`return GATTResult(success=True, …, metadata={"simulated": True})` on `ImportError`) and `:309` (`self._services = self._get_simulated_services()`); `dfs/modules/exploitation/hotspot/mitm.py:127,130` (both helper results discarded, then `RUNNING` and `success=True` at `:151,158`) with `_configure_iptables` returning `True` unless an exception is raised; `dfs/modules/exploitation/wifi/handshake.py:341-342` (`self._send_deauth(...)` discarded, `deauth_sent = True`); `dfs/modules/exploitation/usb/backup.py:226` (`success=True, backup_file=output_path` on an adb exit code alone).
- **Consequence:** a host without `bleak` reports a connected BLE device with a service table that belongs to no device; a non-root host reports a MITM `RUNNING` that forwards nothing; an operator debugs "handshake not captured after deauth" when no deauth ran; an evidence file that a user declined on the phone is recorded as created. The read and write branches of `gatt.py` and `wps.py`'s dry run were both already fixed to the opposite rule, so the two halves of the exploitation package now contradict each other.
- **Confidence:** high — every branch is visible, and `_send_deauth` is annotated to return `bool`.
- **Impact / Effort / Risk:** 4 / 2 / 2
- **Proposed change:** make each of the four report the outcome it observed: `success=False` naming the missing dependency for GATT, propagate the iptables/forwarding booleans into `start()`, use `deauth_sent = self._send_deauth(...)` and name a deauth failure, and stat the backup file before claiming it.
- **Verify with:** stubs that make each helper fail; assert `success is False` and the named error — `pytest tests/unit/test_bluetooth_gatt_paths.py tests/unit/test_wifi_handshake_paths.py tests/modules/exploitation/test_wifi_hotspot.py tests/unit/test_usb_backup_content_paths.py -q`.
- **Conductor track:** `an_action_that_did_not_run_must_not_report_success` (bugfix)

#### F-13: APK findings omit Android's own defaults
- **Evidence:** `dfs/modules/apk/static_analysis.py:54` (`if info.get("uses_cleartext_traffic") in {"true", True}`) and `:64` (`if info.get("allow_backup") in {"true", True}`), against `dfs/modules/apk/decompile.py:98-99`, which sets both to `None` when the manifest attribute is absent.
- **Consequence:** `android:allowBackup` defaults to **true**, and `usesCleartextTraffic` defaults to true below `targetSdk 28`. The default, vulnerable configuration is precisely the one that produces no finding, so an APK report's absence of an `allow_backup` row means "not declared" and reads as "not vulnerable".
- **Confidence:** high — the defaults are platform behaviour and the `None` is explicit.
- **Impact / Effort / Risk:** 3 / 2 / 1
- **Proposed change:** resolve the default from `target_sdk` when the attribute is absent, emit the finding, and carry `"defaulted": true` in its details so a reader knows it was inferred.
- **Verify with:** a manifest without `allowBackup` yields an `allow_backup` finding flagged `defaulted` — `pytest tests/unit/test_apk_static_analysis.py -q`.
- **Conductor track:** `an_action_that_did_not_run_must_not_report_success` (bugfix)

#### [upgraded]

#### F-14: The Rust TUI prints capped counts as totals
- **Evidence:** `dfs-tui/src/app/results/forensics_context.rs:10` (`- SQLite tables: {table_count}`) and `:26` (`- Timeline events: {event_count}`), neither reading `summary.truncated`, `hidden_count` or `total_event_count`, which `sqlite_analyzer.py:150-151` and `timeline.py:242-256` both publish. The fragment branch in the same file (`:45-56`) does read the cap, and so does `_tui_callback_forensics.py:236-244`.
- **Consequence:** a capped analysis still prints `SQLite tables: 200` — a sample presented as a census — and `conductor/archive/sqlite_analysis_must_report_truncation_20261025/plan.md` records that "both now say `showing 200 of 205`", which was true of the Python callback and false of this pane. `dfs-tui/src/app/tests/result_view.rs:349` pins the bare-count form as expected.
- **Confidence:** high — the payload fields and the Python counterpart are both in the tree.
- **Impact / Effort / Risk:** 3 / 1 / 1
- **Proposed change:** gate both lines on `truncated` as the fragment branch does, print `showing N of total (K omitted)`, and update the Rust test plus the archived plan's claim.
- **Verify with:** `cargo test --offline` in `dfs-tui` with a capped-payload fixture in `result_view.rs`.
- **Conductor track:** `disclose_every_forensics_cap` (bugfix)

#### F-15: Runtime session paging reads the whole log to serve one page
- **Evidence:** `dfs/core/_case_runtime.py:124` (`text = path.read_text(encoding="utf-8")`) and `:199` (`_paginate_runtime_session_events(log_lines, offset=…, limit=…)`), with the same whole-file read on every cursor step and every GUI poll.
- **Consequence:** memory and latency scale with total session length to serve a 50-event page. The same shape — a whole-file read to page a window — was treated as a defect for the manifest and the runtime reader elsewhere; no measurement exists for this one, so the plan must open with one.
- **Confidence:** medium — the code is certain; the cost is unmeasured, and a typical session may be small enough not to matter.
- **Impact / Effort / Risk:** 3 / 3 / 2
- **Proposed change:** read the requested window with `itertools.islice` over an open handle (and a bounded `deque` for the tail), keeping the verdict from the same handle so "the verdict and the events agree" survives.
- **Verify with:** a Measure phase first — 100k-line session, time-to-first-page and peak memory before/after — then `pytest tests/unit/test_runtime_event_reader.py -q`.
- **Conductor track:** `page_the_runtime_log_without_reading_it_all` (refactor)

#### [new feature]

#### F-16: There is no anchor outside the case, so every check compares the case to itself
- **Evidence:** `dfs/core/_case_store.py:86-99` and `:103` — `chain_head_sha256` is computed and returned but never persisted where the case's own writer cannot change it; it is printed by `report.py:193` and drawn by `html_report.py:2552`. The exported bundle and the FRE 902(14) certification (`dfs_headless_cli/report.py`) are the only artifacts that leave the case.
- **Consequence:** a deleted tail (F-8) or a rewritten manifest cannot be distinguished from an untouched case by any check the product runs, because the expectation and the evidence live behind the same permissions. The product's own claim — "a checked claim rather than an assumption" — is only true for damage that is not deliberate.
- **Confidence:** medium — the gap is certain, but the right anchor is a product decision, and personas B, C and E argue (correctly) that an in-case anchor would be worse than none.
- **Impact / Effort / Risk:** 3 / 3 / 3
- **Proposed change:** define a seal that leaves the case: the signed report's digest, the bundle's `events.json` digest, and the chain head, recorded in the certification block and compared on verification; state in the manual what the chain does and does not detect until then.
- **Verify with:** a manual checkpoint — seal a case, delete its newest event, verify the *bundle* and see the mismatch; then `pytest tests/unit/test_report_signing.py -q`.
- **Conductor track:** `anchor_the_case_record_outside_the_case` (feature)

#### [UI/GUI/UX/GUX]

#### F-17: Three device quick actions cannot work, and the failure erases itself
- **Evidence:** `kokertechdfs/ui/main_window.py:953` (`"device.screenshot"`), `:956` (`"device.logcat"`), `:970` (`"device.reboot"`); the action table has only `device.connect`, `device.info`, `device.list`, `device.shell` (`dfs_headless_cli/action_capability_catalog.py:199-214`, `dfs_headless_cli/actions/registry.py:88-90`), and the registry answers `ActionResult(ok=False, error="Unsupported action: …")` for an unknown id (`dfs_headless_cli/actions/registry.py:258-259`). `_start_quick_action` enqueues on `_quick_scheduler` (`main_window.py:980`) without the `register_job` call the module path uses at `:861`; the failure is shown by `set_error(..., duration_ms=3000)` at `:990`; `StatusBar.set_busy` (`status_bar.py:224`) has no caller outside tests.
- **Consequence:** Shot, Logcat and Reboot can never succeed. Each press shows a banner for three seconds, leaves no job row, and the status line returns to empty — indistinguishable, at a glance, from success. Reboot first makes the examiner confirm a destructive operation that is then rejected. With no active case, the screenshot path is a bare filename relative to the frozen exe's working directory (`:951`).
- **Confidence:** high — repo-wide search finds these three ids only in `main_window.py`, its untracked build copy, and its tests; the GUI suite drives a fake callback (`tests/gui/test_main_window_job_runs.py:24`).
- **Impact / Effort / Risk:** 4 / 2 / 1
- **Proposed change:** back the buttons with actions that exist (`device.shell` with `screencap`/`logcat`/`reboot`, registering the screenshot in the case if one is active), register a job row and hold a visible busy state for the lane, make the failure persistent until dismissed, and name the absolute path on success.
- **Verify with:** a GUI test that dispatches through the real registry and asserts a job row and a non-error result — `pytest tests/gui -k quick_action -q`.
- **Conductor track:** `wire_the_device_quick_actions` (bugfix)

#### F-18: Closing a module window blocks the event loop for up to ten seconds per lane
- **Evidence:** `kokertechdfs/ui/module_window.py:625` (`self._scheduler.shutdown()` inside `closeEvent`, on the GUI thread) with `kokertechdfs/workers.py:76-77` (`_SHUTDOWN_GRACE_MS = 2000`, `_SHUTDOWN_ESCALATED_WAIT_MS = 8000`) and the case-switch loop at `main_window.py:1236-1238` closing every open window in turn.
- **Consequence:** N windows with in-flight device calls freeze the UI for up to 10 s each, serially, during quit and case switch — exactly when the examiner believes the operation was abandoned. Windows paints "Not responding"; the retained lane's result is later delivered to a window that no longer exists.
- **Confidence:** high.
- **Impact / Effort / Risk:** 3 / 2 / 2
- **Proposed change:** keep the wait but put it behind a visible "finishing <action> on <serial>…" state with a cancel, as §7 persona D argues; do not detach the lane into a window that is gone.
- **Verify with:** a GUI test with a lane that sleeps 3 s; assert a modal/state appears and the event loop still ticks — `pytest tests/gui/test_module_window.py -q`.
- **Conductor track:** `stop_blocking_the_event_loop_on_close_and_export` (bugfix)

#### F-19: Triage can be destroyed with its worker still running
- **Evidence:** `kokertechdfs/ui/triage_wizard.py:479` — `worker.wait(5000)` with the return value discarded, while the worker is created with `parent=self` (`:341`) and `open_triage_wizard` holds only a local `dlg` (`main_window.py:918-926`).
- **Consequence:** a stage that outlives five seconds — an ADB call against a device that just went unauthorized — leaves the dialog to be destroyed with a live `QThread`, which Qt turns into `QThread: Destroyed while thread is still running` and an interpreter abort. That is the failure `workers.py:71-77` was written to prevent for module lanes; the triage path still has it.
- **Confidence:** high.
- **Impact / Effort / Risk:** 4 / 2 / 2
- **Proposed change:** check the `wait` result and retain the worker (parent it to the application, park it in a module-level set) when it is still running, as `WorkerScheduler._retained_lanes` does.
- **Verify with:** a stage that sleeps 6 s, rejected; assert the process survives and the lane is retained — `pytest tests/gui -k triage -q`.
- **Conductor track:** `stop_blocking_the_event_loop_on_close_and_export` (bugfix)

#### F-20: Export runs on the GUI thread with no progress and no cancel
- **Evidence:** `kokertechdfs/ui/export_orchestrator.py:171` — `export_case_bundle(...)` called directly in the button's slot; `:113` does the same for report generation.
- **Consequence:** on a multi-gigabyte case the window, the device poller, the job monitor and the record-verifier labels stop repainting while every artifact is hashed and the ZIP is deflated. A slow export is indistinguishable from a hung app, and the operator's likely response is to kill it mid-write.
- **Confidence:** high; the duration is unmeasured on a large case.
- **Impact / Effort / Risk:** 3 / 3 / 2
- **Proposed change:** run the export through the existing worker lane, report `Exporting… (n of m artifacts)`, and allow cancel with a partial-file discard.
- **Verify with:** a 500-artifact case; assert the event loop ticks during export — `pytest tests/gui/test_bundle_export_filters.py -q` plus a timing test.
- **Conductor track:** `stop_blocking_the_event_loop_on_close_and_export` (bugfix)

#### F-21: Two guards pass the thing they exist to reject
- **Evidence:** `scripts/check_doc_paths.py:198` — `if int(first) < 1 or last > total:` with no `first <= last`, so a range that starts past the last line passes whenever its end is inside the file: `900-3` against a 10-line file satisfies `900 >= 1` and `3 <= 10`; `packaging/dfs.spec:67-68` makes the `dfs/templates` datas entry conditional while `:51-61` refuses to build without `docs/`, and `packaging/kokertechdfs.spec:120-124` repeats it.
- **Consequence:** the citation guard — the gate that keeps this project's living documentation honest — accepts a citation pointing at nothing, and a build without the report templates succeeds and then fails on the user's first `report generate`, which is the failure its sibling guard exists to prevent.
- **Confidence:** high for both; a realistic tree cannot lose `dfs/templates` (it is committed), so the spec gap is a guard hole rather than an observed failure.
- **Impact / Effort / Risk:** 2 / 1 / 1
- **Proposed change:** reject `first > last` and a start past EOF with the same message, and add `dfs/templates/*.html` to each spec's required inputs.
- **Verify with:** `pytest tests/unit/test_doc_paths.py tests/unit/test_packaging_specs.py -q` with the two new ranges and the template case.
- **Conductor track:** `guards_that_cannot_fail_are_not_guards` (bugfix)

#### Smaller findings, recorded not ranked

| Finding | Evidence | Tag | Why it is not a full record |
|---|---|---|---|
| README version badge says 1.3.0 against pyproject 1.4.0 | `README.md:9`, `pyproject.toml:7`, `dfs/core/version.py:46` | `[improved]` | one-line fix; nothing depends on it |
| `AppContext` builds `AdbClient` with no rate limiter, so the configured throttle is inert in the GUI | `kokertechdfs/bridge.py:183`, `dfs/core/adb.py:72-74` | `[improved]` | one-line fix; the CLI throttles correctly |
| `--output` outside `--case-dir` writes then fails, where `report` documents a graceful path | `dfs_headless_cli/forensics.py:39-58`, `intel.py:124-140`, `report.py:130`, `dfs/core/_case_artifacts.py:432` | `[improved]` | same rule, two behaviours; align the helper |
| `intel ioc-db-list --limit` accepts 0 and negative, which SQLite reads as "nothing" and "no bound" | `dfs_headless_cli/intel.py:458-459` | `[improved]` | one `IntRange`; siblings already bound theirs |
| A job-log line that fails to parse is presented as a fresh `info` event; a directory at the path is `status="empty"` | `dfs/core/_case_jobs.py:145-146`, `:137-138` | `[improved]` | `_case_runtime.py:168-181` is the pattern to copy |
| A `doctor` staleness check uses mtime, so a bundle from another version reads `ok` | `scripts/agent_doctor.py:44` | `[improved]` | the release gate already answers correctly |
| Two never-loaded 12–13 KB templates ship in `dfs/templates/` | `html_report.py:1609-1612`, `packaging/dfs.spec:67` | `[improved]` | delete them, or the next maintainer edits the wrong file |
| `version.py` rewrites two tracked files in text mode, converting them to CRLF on Windows | `dfs/core/version.py:21-29`, `dfs-core/Cargo.toml`, `dfs/__init__.py` | `[improved]` | no functional effect; whole-file diffs |
| `MAX_PIN` is 99,999,999 while its refusal says 10,000,000; the generator can materialise 10 M PINs | `dfs-core/src/exploit/wps.rs:6,54` | `[improved]` | wrong sentence, no caller |
| YARA's rule cache poisons on one panic | `dfs-core/src/yara_scan.rs:30-32,39-41,50-52,92-93` | `[improved]` | one `unwrap_or_else` per lock |
| `restore_terminal` is skipped on a panic path; the test named for it is empty | `dfs-tui/src/lib.rs:45-46,116-121` | `[improved]` | needs a drop guard, not a one-liner |
| A pcapng with no Interface Description Block is decoded as Ethernet | `dfs-core/src/pcap.rs:462` | `[improved]` | one `Option`; no such capture in the suite |
| A registered report artifact that cannot be read vanishes from the report | `dfs/modules/reporting/context.py:440,624` | `[improved]` | same shape as F-1, one layer up |

---

## 7. Pass B — persona critiques

Personas run for this scan: **the DFIR examiner** (defend the case in a hearing), **the
adversary** (make the tool assert something false), **the release engineer** (ship it),
**the interaction designer** (use it at a bench, under time pressure), **the maintainer**
(inherit it). Each wrote without seeing the others; each had to name one Pass A finding
it believes is wrong.

#### Persona: the DFIR examiner — admissibility and completeness

**Unique finding** (raised by no other pass):
- **Evidence:** `dfs/templates/technical_report.html:265` — the evidence inventory renders `evidence_inventory[:100]`, and the Download CSV button builds its rows by scraping that rendered table.
- **Consequence:** the exhibit list an examiner hands over is 100 rows long on a 3,000-artifact case, with nothing stating a total. An opposing expert who counts the manifest against the CSV finds 2,900 unexplained artifacts. This is the one cap in the product that reaches a courtroom.
- **Impact / Effort / Risk:** 3 / 1 / 1

**Disagreements with Pass A:**

| Pass A finding | This persona's position | Reasoning |
|---|---|---|
| F-10 | Wrong place to fix it | Writing an `exploit.refused` event into the case's hash chain puts an authorisation refusal, which touched no evidence, into the acquisition record and hands a defence expert an event to explain. The operator log and the authorisation trail already hold it. |

**What this lens explicitly cannot judge:** whether the hash chain, tool provenance and
method would satisfy a court's admissibility standard — a legal and procedural
judgement. It read templates rather than rendering them.

#### Persona: the adversary — break an invariant

**Unique finding** (raised by no other pass):
- **Evidence:** `dfs-core/src/pcap.rs:462` — `let mut link_type = 1;` stands when a pcapng section has no Interface Description Block, and `next_packet` then decodes every Enhanced Packet Block as Ethernet.
- **Consequence:** a legal pcapng whose IDB is missing (a writer that crashed between section header and IDB) yields MACs, ports and DNS names that appear nowhere in the capture, counted as a successful parse of `total_packets`; nothing in the JSON says the link type was assumed.
- **Impact / Effort / Risk:** 3 / 1 / 2

**Disagreements with Pass A:**

| Pass A finding | This persona's position | Reasoning |
|---|---|---|
| F-8/F-16 | Anchoring inside the case is worse than the current gap | An anchor in `case_manifest.json` is rewritable by whoever deleted the events. That publishes a stronger claim with no added evidence. Anchor outside the case (sealed report digest, bundle digest) or say plainly that the chain detects accidental damage, not a writer with case access. |

**What this lens cannot judge:** runtime and hardware paths, whether a recovered
fragment is forensically valid as opposed to well-formed, and whether a guarded action
was lawful.

#### Persona: the release engineer — the artifact users run

**Unique finding** (raised by no other pass):
- **Evidence:** `scripts/check_bundle_version.py` exits 1 here — both `dist/` bundles report v1.3.0 against `pyproject.toml:7`'s 1.4.0 — while `scripts/agent_doctor.py:44` reports that bundle `ok` from its mtime.
- **Consequence:** the session-start instrument green-lights a binary the release gate rejects. Anyone running `dist\dfs\dfs.exe` exercises 1.3.0 while reading 1.4.0's source, and CI cannot catch it because its bundle job freezes from HEAD.
- **Impact / Effort / Risk:** 3 / 1 / 1

**Disagreements with Pass A:**

| Pass A finding | This persona's position | Reasoning |
|---|---|---|
| F-8 | Over-rated and pointed at the wrong layer | A correct fix means a new on-disk field, a migration for every existing case and a redefinition of `verified`, for a threat the product cannot exclude. Narrow the docstring before 1.4.0; the exported bundle and the signed certification are the defensible release answer. |

**What this lens cannot judge:** whether any finding reproduces on a real device or a
real customer, visual/accessibility correctness, and — with no remote — any actual CI
run or tag. Every release claim in `docs/RELEASING.md` is unexecuted here.

#### Persona: the interaction designer — the bench, under time pressure

**Unique finding** (raised by no other pass):
- **Evidence:** `kokertechdfs/ui/main_window.py:990` shows a failed quick action with `duration_ms=3000`; `:980` enqueues without the `register_job` call used at `:861`, and `status_bar.py:224`'s `set_busy` has no caller.
- **Consequence:** the examiner triggers Shot with one hand, looks at the phone, looks back to a screen identical to success — banner gone, buttons enabled, no job row, no busy indicator. The failure exists only in a log they must open and search.
- **Impact / Effort / Risk:** 3 / 1 / 1

**Disagreements with Pass A:**

| Pass A finding | This persona's position | Reasoning |
|---|---|---|
| F-18 | Right about the stall, wrong about the remedy | Detaching the lane into a windowless thread would keep a rooted device call writing into the case with no window, no job row and no way to cancel — the examiner would believe they cancelled. Keep the wait, show "finishing <action> on <serial>…" with a cancel, and rate the finding higher because quit and case switch take the same path. |

**What this lens cannot judge:** no window was opened. Contrast, legibility,
screen-reader rendering and layout at 150 % scaling are unchecked; tab order is inferred
from code, not walked.

#### Persona: the maintainer — is the written record true

**Unique finding** (raised by no other pass):
- **Evidence:** `dfs-tui/src/lib.rs:116-121` — `test_restore_terminal_idempotent` has an empty body whose comment claims "The actual behavior is tested in integration tests"; `dfs-tui/` has no `tests/` directory, and the only references to `restore_terminal` are its definition (`:61`) and one call site (`:46`).
- **Consequence:** `cargo test` counts a test whose only assertion is its name, so the "188 passed" figure quoted in archived verification records is honest as a runner count and misleading as a coverage claim. The property itself is untested, and `:46` restores only after `run_app` returns `Ok`.
- **Impact / Effort / Risk:** 2 / 1 / 1

**Disagreements with Pass A:**

| Pass A finding | This persona's position | Reasoning |
|---|---|---|
| F-8 | The observation is right, the framing is not | The store is a local file owned by the same principal who would tamper with it; `chain_head_sha256` already exists and is rewritable by the same privileges. Fix the docstring first; treat an external anchor as a product decision, because "fixing" it in code gives the product a stronger claim than it can support. |

**What this lens cannot judge:** whether these gaps are forensically material, whether a
fix is worth its cost, GUI behaviour, and whether a finding will be made moot by work
already in flight.

---

## 8. Pass C — synthesis (the critique of the critique)

### 8.1 Deduplication

- **Four caps became one finding (F-5)** and the report-template cap became a fifth
  (F-6), because they share a root cause: a ceiling is applied and the ceiling is not
  published. Five separate "add a truncated flag" findings would have hidden that.
- **Four "an action that did not happen is reported as one that did" sites became one
  finding (F-12)** — GATT, MITM, deauth, backup — plus F-13's APK defaults, which is the
  same confusion in an analysis rather than an action.
- **F-2 and F-3 stayed separate** although both are in `recovery.py`: one is "trusts a
  file it did not validate", the other is "refuses the one case the sidecars exist for".
  Different fixes, different tests.
- **F-8 and F-16 were split** after three personas made the same argument: the cheap
  fix is a sentence, and the expensive fix is a decision. Merging them would have made
  the honest fix wait for the product decision.

### 8.2 Contradictions and resolutions

| Contradiction | Position A | Position B | Resolution and why |
|---|---|---|---|
| What to do about the chain's tail | The examiner wants a check that catches a deleted tail | The adversary, the release engineer and the maintainer all say an anchor inside the case is worthless | **Both are right at different costs.** Narrow the claim now (F-8, one sentence, one test) because it is a false statement in the tree today. Define the anchor as something that leaves the case (F-16) and gate it on the seal, not on a new field a case's writer can rewrite. Do **not** add `chain_head` to `case_manifest.json` |
| Where a refused exploitation attempt is recorded | Pass A: in the case, because that is the audit trail | The examiner: not in the acquisition chain — it touched no evidence | Record it in the operator/authorisation trail and have the case reference that trail. The EV record stays what it says it is; the refusal is still discoverable from the case |
| Blocking close | Pass A: stop blocking the GUI thread | The interaction designer: do not detach a device call from the window that can cancel it | Keep the wait, make it visible and cancellable. The defect is the silence, not the wait |
| Is F-8 as severe as F-1/F-9 | Pass A scored it 3 | Three personas: a docstring defect | Keep the score, re-scope the fix to the sentence and the test. The meter moves to F-16, where the decision is |

### 8.3 Blind spots — what every pass missed

- **The PowerShell front end.** `scripts/Dfs.psm1` (619 lines) and four `.ps1` files got
  no semantic pass at all. It is the one surface whose exit codes and error text nobody
  checked, and it ships.
- **The 3.12 floor.** The full suite ran in 3.14. `scripts/check_python_floor.py` was not
  run, so nothing in this report says the product works on its declared floor.
- **No device, no window, no fuzz run.** Every hardware path, every visual claim and
  every fuzz target is unexercised here.
- **`dfs/modules/security/` and `dfs/modules/runtime/`** — 20-odd files that the frida
  bridge and the security module live in — were grepped, not read. The generated
  `java-bridge-preamble.js` was not audited beyond its character profile.
- **The conductor archive** (304 files) was not re-read. The one written claim that
  turned out false (§7, persona E) was found by following a finding, not by auditing the
  archive — so there may be more, and a claim-by-claim sweep of 62 archived plans is its
  own piece of work.

### 8.4 Ranked best options

Ranked by impact ÷ (effort × risk), then by confidence. The ratio favours cheap honesty
fixes, which is why the top of this table is not the top of §1: a ratio is a
cost-effectiveness measure, not an importance one.

| Rank | Option | Tag | Impact | Effort | Risk | Confidence | Ratio | Depends on |
|---|---|---|---|---|---|---|---|---|
| 1 | Narrow the event-chain claim, and the archived SQLite plan's TUI claim, to what is checked | `[improved]` | 3 | 1 | 1 | high | 3.00 | — |
| 2 | Make the Rust TUI read `truncated`/`hidden_count` for tables and timeline | `[upgraded]` | 3 | 1 | 1 | high | 3.00 | — |
| 3 | Stop capping the report's evidence inventory silently, and export the CSV from the context | `[improved]` | 3 | 1 | 1 | high | 3.00 | — |
| 4 | Wire the three device quick actions to real handlers, with a job row and a persistent failure | `[UI/GUI/UX/GUX]` | 4 | 2 | 1 | high | 2.00 | — |
| 5 | Close the two guards that pass what they exist to reject | `[improved]` | 2 | 1 | 1 | high | 2.00 | — |
| 6 | Publish every forensics cap: ALEAPP rows, carve matches, undated items, HTTP lists | `[improved]` | 3 | 2 | 1 | high | 1.50 | — |
| 7 | Emit an APK finding for Android's default `allowBackup`/cleartext | `[improved]` | 3 | 2 | 1 | high | 1.50 | — |
| 8 | Read a headerless database through its sidecars instead of refusing it | `[improved]` | 3 | 1 | 2 | high | 1.50 | F-2's page-size work |
| 9 | Record a refused exploitation attempt in the authorisation trail | `[improved]` | 3 | 2 | 1 | high | 1.50 | — |
| 10 | Give the forensics registry a failed-file channel | `[improved]` | 4 | 2 | 2 | high | 1.00 | — |
| 11 | Register every exploit output the CLI writes inside a case | `[improved]` | 4 | 2 | 2 | high | 1.00 | — |
| 12 | Validate the WAL header and frame checksums before reporting transactions | `[improved]` | 4 | 2 | 2 | high | 1.00 | — |
| 13 | Name a failed timeline source instead of returning an empty one | `[improved]` | 4 | 2 | 2 | high | 1.00 | — |
| 14 | Stop GATT/MITM/deauth/backup reporting a success they did not observe | `[improved]` | 4 | 2 | 2 | high | 1.00 | — |
| 15 | Retain the triage worker when `wait` times out | `[UI/GUI/UX/GUX]` | 4 | 2 | 2 | high | 1.00 | — |
| 16 | Make close, quit, case switch and export visible instead of blocking | `[UI/GUI/UX/GUX]` | 3 | 2 | 2 | high | 0.75 | — |
| 17 | Give `intel reputation` a status and one aggregation function | `[improved]` | 3 | 2 | 2 | high | 0.75 | — |
| 18 | Merge the custody log across runs instead of replacing it | `[improved]` | 3 | 2 | 2 | high | 0.75 | — |
| 19 | Page the runtime log without reading it whole | `[upgraded]` | 3 | 3 | 2 | medium | 0.50 | a measurement |
| 20 | Anchor the case record outside the case | `[new feature]` | 3 | 3 | 3 | medium | 0.33 | F-8, a seal decision |

**The one thing to fix first** is rank 10 in this table and rank 1 in §1: the forensics
registry's failure-as-absence. It is the product's stated correctness property, it
affects every artifact family at once, and the shape of the fix already exists one
module over.

### 8.5 Rejected options, and why

- **Anchor `chain_head_sha256` in `case_manifest.json`.** Rejected: three independent
  personas showed the anchor would sit behind the same permissions as the events it
  anchors, so the check would publish a stronger claim with no more evidence.
- **Record refusals as `exploit.refused` events in the case store.** Rejected for the
  case chain; accepted for the authorisation trail. A refusal is not evidence about the
  device, and mixing it in makes the acquisition record harder to defend.
- **Raise the caps** (ALEAPP 500, carve 50, HTTP 200/120, report 100). Rejected: the cap
  is a defensible resource bound. The defect is that the reader is not told it was hit.
- **Add a simulation flag to GATT and keep the simulated table.** Rejected: a flag nobody
  reads is how this defect got here. Report failure, and let a caller opt into a
  simulation explicitly if one is ever wanted.
- **A whole-tree reformat to fix the CRLF and trailing-whitespace findings.** Rejected:
  9 files and 25 CRLF files are a hygiene note, and a whole-tree format would bury every
  real change in the next review. Fix `version.py`'s write mode and stop there.
- **Re-proposing the 2026-10-25 audit's 69 findings.** Rejected: 62 are archived with
  verification records and 7 remain open with their own tracks. This pass reports only
  what the tree does today, and it names the one archived claim it found to be false.
- **Making the bundle version check a pytest gate.** Rejected: `dist/` is untracked and
  absent in CI checkouts; the check belongs in `agent_doctor`, where a developer sees it,
  not in a suite that would have to skip.

---

## 9. Conductor handoff

**Status:** conductor is installed (`conductor/product.md`, `conductor/tech-stack.md`,
`conductor/tracks.md`, `conductor/workflow.md`). No track was scaffolded by this scan —
creating one is a change to the project's registry, so it waits for the user's choice.

The proposed set, in the structure the registry uses (one directory per finding, with
`spec.md`, `plan.md`, `metadata.json`):

| Proposed track | Covers | Type | Severity | Phase sketch |
|---|---|---|---|---|
| `forensics_parse_failures_must_not_read_as_absent` | F-1 | bugfix | high | Red test (truncated artifact beside a valid one) → per-file status channel → summary fields → CLI/TUI sentence |
| `disclose_every_forensics_cap` | F-5, F-6, F-14 | bugfix | medium | One red test per cap → probe past each cap → `showing N of M` in CLI, TUI and report → CSV from the context |
| `exploit_outputs_must_be_registered` | F-9 | bugfix | high | Red test on one command → shared helper or `ScopeCaseCommand` hook → all 18 sites → bundle export carries them |
| `an_action_that_did_not_run_must_not_report_success` | F-12, F-13 | bugfix | high | One red test per site (GATT, MITM, deauth, backup, APK defaults) → report only what was observed |
| `wire_the_device_quick_actions` | F-17 | bugfix | high | Red GUI test through the real registry → real action ids → job row + persistent failure + busy state |
| `read_the_wal_before_trusting_it` | F-2, F-3 | bugfix | high | Red tests (bogus WAL, headerless DB with a WAL) → magic/version/checksum validation → sidecar fallback page size |
| `timeline_must_name_a_failed_source` | F-4 | bugfix | high | Red test with a truncated manifest → `(sources, error)` → per-source status |
| `a_failed_lookup_is_not_a_clean_score` | F-11 | bugfix | medium | Red test with a raising provider → `status`/`errors` → one aggregation function |
| `keep_the_custody_log_across_runs` | F-7 | bugfix | medium | Red test with two processes → merge key → never replace in place |
| `record_a_refused_exploitation_attempt` | F-10 | bugfix | medium | Red test → authorisation-trail row → case reference |
| `stop_blocking_the_event_loop_on_close_and_export` | F-18, F-19, F-20 | bugfix | high | Red GUI test per path → visible/cancellable wait → export lane → event-loop tick assertions |
| `narrow_the_event_chain_claim` | F-8 | refactor | medium | One sentence in the docstring + the test that deletes `MAX(event_id)` and asserts the narrow verdict; then the archived TUI claim |
| `guards_that_cannot_fail_are_not_guards` | F-21 | bugfix | low | Two red cases in `test_doc_paths.py`, one template case per spec |
| `anchor_the_case_record_outside_the_case` | F-16 | feature | medium | Product decision first (what leaves the case), then seal/bundle digest comparison |
| `page_the_runtime_log_without_reading_it_all` | F-15 | refactor | low | Measure (100k lines) → windowed read → same verdict/events guarantee |

The smaller findings in §6 are deliberately not proposed as tracks: each is a one-line
change that belongs in whichever track already touches the file, except the dead
templates and the README badge, which are better done in one hygiene commit.

---

## 10. Verification appendix

| Claim in this report | How to reproduce |
|---|---|
| Coverage numbers, tiers, character profile | `./.venv/Scripts/python.exe .agents/skills/project-xray-deep-scan-triscale-audit/scripts/xray_sweep.py --root . --out _xray_scan` — 1,159 files / 10.3 MB, tier1 764 / tier2 359 / tier3 36, exit 0 |
| The suite is green today | `./.venv/Scripts/python.exe -m pytest -q` — exit 0; `--collect-only` reports 2,346 tests in 267 files |
| The `dist/` bundle is stale | `./.venv/Scripts/python.exe scripts/check_bundle_version.py` — exit 1, both exes report v1.3.0 against pyproject 1.4.0 |
| No curly quote or NBSP in code | `grep -rlP "[\x{2018}\x{2019}\x{201c}\x{201d}\x{00a0}]" --include=*.py --include=*.rs dfs dfs-core dfs-tui dfs_headless_cli kokertechdfs scripts` — 0 files |
| CRLF code inventory | git-tracked `.py/.rs/.ps1/.toml/.js` files containing `\r\n`: 25, none mixed |
| Credential sites are harmless | `_xray_scan/digest.md` §Security surface — path, line and pattern only; 23 sites, all fixtures, detectors, reports or changelog prose |
| Three quick actions have no handler | `grep -rn "device\.screenshot\|device\.logcat\|device\.reboot" --include=*.py .` — only `kokertechdfs/ui/main_window.py` (and its untracked build copy) |
| Exploit CLI registers nothing | `grep -rn register_case_artifact dfs_headless_cli/exploit/` — no output; 18 `write_json(output, …)` sites |
| Docs and skill guards pass | `scripts/check_doc_paths.py`, `scripts/check_agent_assets.py` — both exit 0 |
| This report's citations resolve | `./.venv/Scripts/python.exe .agents/skills/project-xray-deep-scan-triscale-audit/scripts/check_report_citations.py --report SCAN_REPORT_Dfs_20261031.md --root .` |

**Scan limits and honest caveats:** no device, no rooted pull, no live network feed and
no window opened. The PowerShell front end, `dfs/modules/security/`,
`dfs/modules/runtime/` and the conductor archive received only a grep or nothing at all.
The semantic pass covered about 120 of 764 Tier-1 files; every finding above was
confirmed by reading the cited line, but a file outside those passes may hold a defect
this report does not name. The citation guard verifies that a path exists and a line is
inside the file — not that the line says what the sentence claims; that second check was
performed by hand on every citation here.
