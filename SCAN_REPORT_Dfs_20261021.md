# Project X-Ray Scan Report — Dfs

| | |
|---|---|
| **Project** | `C:/Projects/Dfs` |
| **Scan date** | 2026-10-21 |
| **Git state** | `8b7fb9f` on `main` — clean tree (`docs(conductor): archive the last four 2026-10-20 tracks`) |
| **Scanner** | project-xray-deep-scan-triscale-audit — `xray_sweep.py` v1.0.0 (schema `xray-sweep/1`) |
| **Raw artifacts** | `_xray_scan/inventory.json`, `_xray_scan/digest.md`, `_xray_scan/files.tsv` |
| **Scales run** | macro _(whole tree)_ · micro _(every file)_ · pico _(character level)_ |
| **Passes run** | A critique · B persona critiques (6) · C synthesis |
| **Conductor** | installed — `conductor/tracks.md` present, `conductor/tracks/` empty, fourteen archived tracks |

This is the third scan. The first (`SCAN_REPORT_Dfs_20261016.md`) produced eight tracks, the
second (`SCAN_REPORT_Dfs_20261020.md`) seven; all fifteen are archived and none is active. The
findings below are chosen to be the ones those two scans left behind, not a re-run of them.

---

## 0. How to read this report

- **Findings** are tagged: `[improved]` existing behaviour made better · `[upgraded]` same
  capability raised to a materially better tier · `[new feature]` capability that does not exist ·
  `[UI/GUI/UX/GUX]` interface layer.
- Every finding carries `evidence (file:line)`, `consequence`, `confidence`, `impact/effort/risk`
  and a `verify with` command.
- **Coverage is stated, not implied.** §2 says which files were read semantically and which were
  only profiled mechanically. This scan did **not** read 737 Tier-1 files; it read the ones on the
  case, reporting, network, exploitation, credentials and GUI paths that the findings touch.
- Score meanings — **impact** 1 (marginal) to 5 (users blocked or data at risk); **effort** 1
  (hours) to 5 (weeks); **risk** 1 (isolated, reversible) to 5 (touches core behaviour or user data).

---

## 1. Executive summary

| # | Finding | Tag | Impact | Effort | Confidence |
|---|---|---|---|---|---|
| 1 | A pull that fails leaves a copy of the device's passkey store on the device's `/sdcard` | `[improved]` | 4 | 1 | high |
| 2 | A broken case audit trail still renders a `verified` custody badge, and the CLI that computes the verdict always exits 0 | `[improved]` | 4 | 2 | high |
| 3 | The APK secret scan decompresses every candidate entry with no byte ceiling | `[improved]` | 4 | 2 | high |
| 4 | Text-mined DNS pairs one answer with every query and reads file names as hostnames | `[improved]` | 4 | 2 | high |
| 5 | An exported custody document asserts `verified` when the result carries no verification | `[improved]` | 3 | 1 | high |
| 6 | `extract_dns_records` silently stops at 150 records and the summary counts the cap | `[improved]` | 3 | 1 | high |
| 7 | An unparseable audit-trail line becomes a normal event stamped with the current time | `[improved]` | 3 | 2 | high |
| 8 | An artifact registered from outside the case is stored as an absolute path and verifies only on that machine | `[upgraded]` | 3 | 3 | medium |
| 9 | The GUI computes the auth-trail verdict (`status`, `broken_at`) and shows none of it | `[UI/GUI/UX/GUX]` | 3 | 2 | high |

**The one thing to fix first:** move the passkey cleanup `rm -f` into a `finally` — because a
failed `adb pull` currently leaves a copy of `/data/data/.../Web Data` on a suspect device's
world-readable `/sdcard`, and the fix is one line in a path that already exists.

---

## 2. Coverage ledger

| Tier | Meaning | Files | Bytes | Semantic reading |
|---|---|---|---|---|
| 1 | authored source | 737 | 5.7MB | ~45 files read in full or in cited windows this scan; the rest profiled mechanically |
| 2 | docs, config, tests, generated text | 181 | 3.1MB | conductor docs, CI, `pyproject.toml`, `deny.toml`, `.gitattributes` read; test files read where a finding depends on them |
| 3 | binary, vendored, oversized | 130 | 163.0MB | inventory only |
| — | **total walked** | **1048** | **171.8MB** | |

- Characters profiled character-by-character: **9,227,123** across **226,373** lines.
- Bulk trees content-skipped: `target` (19,455 files / 14.0 GB), `dfs-core/fuzz/target` (3,442 /
  1.2 GB), `.venv` (19,777 / 1.0 GB), `.venv-312/Lib/site-packages` (20,022 / 938 MB), `build`
  (23 / 134 MB), `__pycache__` (741 files across four trees), `.git`, `.swarm`. All are machine
  output or dependency caches; none holds authored source. `packages/` and `bin/` do not exist, so
  no re-inclusion was needed.
- **Files read in full during this scan:** the case core (`dfs/core/_case_store.py`,
  `_case_artifacts.py`, `_case_reporting.py`, `_case_runtime.py`, `_case_jobs.py`, `_case_common.py`,
  `custody.py`, `hashing.py`, `case.py`), the reporting path (`dfs/modules/reporting/context.py`,
  `html_report.py`, `chain_of_custody.py`, `pdf_report.py`, `dfs_headless_cli/report.py`), the
  network path (`parser.py`, `capture.py`, `api_discovery.py`, `_pcap_dns.py`, `dfs-core/src/pcap.rs`),
  the credentials path (`fido2.py`, `_passkey_exports.py`, `pin.py`), the exploitation path
  (`adb_tcp/connector.py`, `usb/lock_bypass.py`, `action_policy.py`, `authorization.py`,
  `auto_exploit.py`, `results.py`), the GUI path (`app.py`, `ui/main_window.py`,
  `ui/result_view.py`, `ui/export_orchestrator.py`, `exports.py`, `auth_log.py`, `workers.py`),
  plus `dfs_headless_cli/main.py`, `tui_callback.py` and the `_tui_callback_*` modules.
- **Files profiled mechanically only:** the remaining 692 Tier-1 files, chiefly `dfs/modules/apk/*`,
  `dfs/modules/runtime/*`, `kokertechdfs/ui/*` beyond the three named above, `dfs-tui/src/*` and
  `tests/*`.
- **Not covered at all, and why:** runtime behaviour of every path that needs a live device, a
  Frida-instrumented process, or a real capture; `dfs-tui` beyond the inventory; the 130 Tier-3
  binaries. The findings below are static-reading findings plus one measured gap (none required a
  device to establish the defect).

---

## 3. Macro scan

### 3.1 Shape and architecture

Four deliverables in one tree: a Python engine (`dfs/`, 241 files / 42.3 MB, of which 27 MB is the
compiled `dfs_core.pyd`), a Rust core with the parsers (`dfs-core/`, 21 Tier-1 files), a Rust TUI
(`dfs-tui/`, 93 files), and two front ends — a headless Click CLI (`dfs_headless_cli/`, 63 files)
and a PySide6 desktop app (`kokertechdfs/`, 57 files). The layering is real: `dfs/core/` owns the
case, custody and artifact records; `dfs/modules/` owns acquisition and analysis; both front ends
talk to the same action registry rather than to modules directly.

The mass sits where the risk sits: `dfs/modules/reporting/context.py` (1,108 lines) and
`html_report.py` (2,533) build a report from a case, and `dfs/core/_case_*.py` (2,600+ lines across
six files) record what that report is allowed to claim. The evidence-integrity theme of both prior
scans is therefore structurally correct — this project's product *is* a defensible claim about
bytes — and the findings below are the places where a claim is still made more confidently than the
record supports.

### 3.2 Dependencies and build

`pyproject.toml` (213 lines) plus `kokertechdfs/pyproject.toml` for the GUI, `maturin.toml` for the
native module, a Cargo workspace (`Cargo.toml`, 4 lines) covering `dfs-core` and `dfs-tui`, and
`uv.lock` (641 KB) as the only lockfile. `rust-toolchain.toml` pins the toolchain; `deny.toml`
carries twelve documented advisory ignores forced by `yara-x`'s pinned `wasmtime`/`zip`/`pyo3`,
and its four dead `[licenses].allow` entries were removed on 2026-10-20. Build inputs are pinned
where it matters: the Frida bridge JS is pinned by sha256 with a provenance sidecar and a rebuild
recipe.

Nothing in the build is unreproducible. The gap is not dependency hygiene, it is that `dfs.pdb`
(1.5 MB) and `dfs/dfs_core.pdb` (13 MB) sit in the working tree while `target/` is 14 GB on disk —
both machine output, both ignored or budgeted, neither shipped.

### 3.3 Tests and CI

231 test files, 210 detected by path convention, 1,718 passing on CPython 3.12.10 with
`-m "not integration"` (measured 2026-10-20, recorded in `conductor/tracks.md`). Two workflows:
`.github/workflows/ci.yml` (283 lines) runs pytest across the version matrix, `ruff` format/check,
`ty`, `bandit`, `pip-audit`, `cargo fmt`, `clippy`, `cargo test --workspace`
(`ci.yml:170`), `cargo deny`, `uv build`, the footprint check and the corpus-drift guard;
`.github/workflows/fuzz.yml` (95 lines) runs the five targets on a schedule with no PR trigger.

**The repository has no remote.** `git remote -v` is empty, so neither workflow has ever executed:
every green result in this project's history is a hand-run of the command the workflow calls. That
is a standing limitation, recorded in `conductor/tracks.md` under the 2026-10-17 open limitations,
and it is the reason this report does not treat "CI is configured" as evidence that CI passes.

### 3.4 Documentation and repo hygiene

`README.md` (482 lines), `CHANGELOG.md` (731), `conductor/` with product, tech-stack,
product-guidelines, workflow and tool-use rules, plus a per-module reference generated by
`scripts/gen_modules_reference.py` with a drift test. `AGENTS.md` is a template that was never
filled in — every section still reads `- Setup:` / `- Dev:` / `- Test:` with nothing after it. An
agent or a new maintainer reading it learns the shape of the file and none of the commands.

Character-level hygiene is weaker than the documentation suggests: **155 files are CRLF-only**, 9
lack a final newline, 8 carry trailing whitespace, and one source file mixes tab and space
indentation (`dfs/modules/runtime/_bridge/java-bridge-preamble.js`, 5 tab lines among 9,907).
`.gitattributes` exists (59 lines), so the CRLF set is a policy decision that has not been applied
to the whole tree rather than an accident — but a Python file that is CRLF-only diffs as fully
changed the first time anyone edits it on another platform.

### 3.5 Security posture

21 credential-shaped sites, and every one is either a test fixture or a documentation example:
`tests/unit/test_apk_secrets.py` deliberately contains an AWS key, a GitHub token, a Slack token, a
Stripe key and a private-key block to exercise the scanner, and two prior scan reports quote key
shapes as evidence. No live secret is checked in. Bandit is wired into CI with a four-line
`bandit.yaml` that narrows the rule set rather than widening it.

The real posture question is not secrets in the tree, it is untrusted input: this tool parses APKs,
pcaps, SQLite databases and DEX headers, and two of the findings below (F-3, F-4) are cases where a
hostile artifact is trusted further than it should be.

---

## 4. Micro scan — every file

### 4.1 Per-area findings

Ordered by Tier-1 file count.

#### Area: `dfs/` (241 files)

| File | Lines | Finding | Tag | Impact |
|---|---|---|---|---|
| `dfs/modules/apk/secrets.py` | 245 | Entry read has no decompressed-size ceiling (F-3) | `[improved]` | 4 |
| `dfs/modules/network/_pcap_dns.py` | 72 | Answer misattribution and filename-as-domain (F-4); silent 150 cap (F-6) | `[improved]` | 4 |
| `dfs/core/_case_reporting.py` | 680 | `verified` for an empty inventory (F-9) | `[improved]` | 3 |
| `dfs/core/_case_runtime.py` | 459 | Unparseable line becomes a timestamped event (F-7); a log that was never read reports `ok` | `[improved]` | 3 |
| `dfs/core/_case_artifacts.py` | 500 | Outside-case artifact stored as an absolute path (F-10) | `[upgraded]` | 3 |
| `dfs/modules/credentials/fido2.py` | 133 | Cleanup skipped when the pull raises (F-1) | `[improved]` | 4 |
| `dfs/modules/reporting/html_report.py` | 2,533 | Custody badge reads only the entry/inventory verdict (F-2) | `[improved]` | 4 |
| `dfs/modules/reporting/context.py` | 1,108 | Comparison integrity rows omit the case-record verdict | `[improved]` | 3 |
| `dfs/core/custody.py` | 279 | Process-global ledger written, never read outside `dump_log` | noted | 1 |

#### Area: `tests/` (231 files)

| File | Lines | Finding | Tag | Impact |
|---|---|---|---|---|
| `tests/unit/test_case_event_chain.py` | 89 | Asserts `case_record_status` on the report dict, which is the last consumer of it | noted | 1 |
| `tests/unit/test_network_parser.py` | 57 | No test pairs two queries with one answer, which is why F-4 survives | `[improved]` | 3 |
| `tests/unit/test_apk_secrets_truncation.py` | — | Covers the file-count cap, not a byte cap | `[improved]` | 3 |

#### Area: `dfs_headless_cli/` (63 files)

| File | Lines | Finding | Tag | Impact |
|---|---|---|---|---|
| `dfs_headless_cli/report.py` | 458 | `report integrity` has no failing exit (F-8); text renderer omits the record verdict | `[improved]` | 3 |

#### Area: `kokertechdfs/` (57 files)

| File | Lines | Finding | Tag | Impact |
|---|---|---|---|---|
| `kokertechdfs/exports.py` | 327 | Export defaults a missing verification to `verified` (F-5) | `[improved]` | 3 |
| `kokertechdfs/auth_log.py` | 283 | Verdict computed, no consumer in the GUI (F-11) | `[UI/GUI/UX/GUX]` | 3 |

#### Area: `dfs-core/` (21 Tier-1 files) and `dfs-tui/` (93 files)

No findings. `pcap.rs` returns parse errors rather than empty results on every path this scan
traced; the corpus-drift guard and the 21 `pcap.rs` tests hold. `dfs-tui` was inventory-only.

### 4.2 Files with no findings

The exploitation path is the cleanest area in the tree: `action_policy.py`, `authorization.py`,
`usb/lock_bypass.py`, `adb_tcp/connector.py` and `results.py` were read against the archived
"exploitation claims that match what happened" acceptance criteria and every one of those criteria
still holds at HEAD — a declined backup, failed pull, offline device and rejected `settings put`
are all `success is False`, and dry runs report `AccessLevel.NONE` both on the result and in the
authorization record.

### 4.3 Mechanical signals worth acting on

- Test-gap signal: **216** Tier-1 source files whose name appears nowhere in a test path. Filtered
  to shipped code (excluding `.agents/`, `.scratch/`, `.aider-desk/`, `.continue/`), the highest-value
  gaps are `dfs/modules/credentials/_passkey_exports.py` and `dfs/modules/network/_pcap_dns.py` —
  both directly implicated in F-1 and F-4 below, and both are the reason those defects have no
  failing test today.
- Duplicate content: **27** hash groups, ~25.3 MB redundant. Excluding toolchains and vendored
  skill copies, the only project-level duplicates are four 33 KB `.cjs` validators copied into
  `.agents/`, `.aider-desk/` and `.continue/` — agent tooling, not shipped code.
- Marker debt: **WARNING** ×35, **SAFETY** ×25, **TODO** ×11, **FIXME** ×11, **HACK** ×11, **BUG**
  ×10. The sites are concentrated in `.agents/skills/*` prose and the two prior scan reports; the
  only source-side `HACK`/`FIXME` cluster outside tooling is in `dfs/modules/runtime/`, which this
  scan did not read semantically.

---

## 5. Pico scan — characters, symbols, numbers

### 5.1 Character-level anomalies

| Category | Files | Interpretation |
|---|---|---|
| Invisible / bidi codepoints | 0 | Clean — nothing in the tree hides code from review. |
| Homoglyphs in identifiers | 4 | All four are documentation: one Cyrillic `c` in `scan-taxonomy.md`, one Cyrillic `a` in three copied `validate-findings.test.cjs`. No identifier in shipped code is homoglyphic. |
| Smart quotes / NBSP / dashes in source | 226 | Real but benign where it is prose. One `.py` file and one `.spec` carry them; the remaining 224 are `.md`, where an em dash is style. The risk is a smart quote inside a *compared string*, and no such site was found. |
| Mixed or CRLF-only line endings | 155 | The largest hygiene number in the scan. Policy exists (`.gitattributes`) and has not been applied tree-wide. |
| BOM | 0 | Clean. |
| Missing final newline / trailing whitespace | 9 / 8 | Cosmetic; no parser in the tree depends on a trailing newline. |
| Mixed tab and space indentation | 1 | `dfs/modules/runtime/_bridge/java-bridge-preamble.js` — 5 tab lines among 9,907. Generated/pinned file; leave it. |
| Generated / minified files | 75 | Overwhelmingly vendored skill docs and the pinned JS bridge. |

### 5.2 Symbol-level findings

- **One function name carries a security decision and does not say so.** `sh_quote`
  (`dfs/modules/credentials/_passkey_exports.py:25`) escapes single quotes but not double quotes,
  and every caller embeds its output inside a double-quoted `su -c "…"` wrapper
  (`dfs/modules/credentials/fido2.py:107`). A device-controlled path containing `"` closes the
  wrapper and the remainder is executed as root on the device. The docstring does not mention the
  wrapper, so the quoting looks complete at the definition.
- **Two string literals decide a verdict that four modules read.** `"verified"`, `"invalid"`,
  `"unverified"` and `"unavailable"` are compared and produced as bare literals in
  `_case_reporting.py`, `_case_runtime.py`, `exports.py` and `html_report.py`. There is no single
  constant, which is how `case_record_status` came to be computed and then not read (F-2).
- **`313` broad excepts** in Tier-1 Python. Most are deliberate best-effort paths with a log line;
  the ones that return a value instead of raising are the ones that matter, and F-7 is the worst of
  them because the returned value is indistinguishable from a real record.

### 5.3 Number-level findings

- `150` — `extract_dns_records` caps its output at 150 records (`dfs/modules/network/_pcap_dns.py:36`)
  and reports nothing about the cap; `summarize_dns_records` then counts the capped list, so
  `query_count` for a busy capture is the cap, not the count.
- `500` — `scan_archive_for_secrets(max_files=500)` bounds *files*, and there is no `max_bytes`
  anywhere in `dfs/modules/apk/secrets.py`; the truncation test covers the 500-file boundary only.
- `maxdepth 5` — `find_passkey_artifacts` (`dfs/modules/credentials/fido2.py:72`) hard-codes the
  discovery depth, so a passkey store at depth 6 is invisible and the result is "no artifacts",
  not "not searched". Same class as the file-count cap, one directory deeper.
- `limit=200` (`fido2.py:93`) — the pull loop is bounded and silent at the boundary, for the same
  reason.
- `_TIMELINE_MAX_ROWS` — the collection timeline caps bars per band and *reports* the remainder in
  the band label. This is the pattern the DNS cap and the passkey limits do not follow: the correct
  behaviour already exists elsewhere in the codebase.

---

## 6. Pass A — comprehensive critique

#### [improved] F-1: A failed pull leaves the passkey copy on the device

- **Evidence:** `dfs/modules/credentials/fido2.py:113` — `su -c "rm -f …"` runs inside the `try`
  block, after `devices.pull(...)`. When the pull raises, control jumps to the `except` at line 115
  and the cleanup never runs.
- **Consequence:** the artifact copied to `/sdcard/dfs-<name>` — a `Web Data` or fido credential
  store — stays on the device. On most Android builds `/sdcard` is readable by any app with storage
  permission, so a forensic tool leaves a copy of the suspect's credential database on the suspect's
  device, and the examiner's case records only "pull failed".
- **Confidence:** high — the control flow is three statements long and the `except` at line 115
  catches everything.
- **Impact / Effort / Risk:** 4 / 1 / 1
- **Proposed change:** move the `rm -f` into a `finally:` around the `pull`, and record a
  `passkey_cleanup_failed` acquisition entry (not just a log line) when the removal itself fails, so
  a case bundle can say "a copy may remain on the device".
- **Verify with:** `pytest tests/unit -k passkey` plus a new test that makes `devices.pull` raise
  and asserts `devices.shell` was still called with `rm -f`.
- **Conductor track:** `passkey_pull_cleanup_leaves_device_copies` (bugfix)

#### [improved] F-2: A broken audit trail still renders a verified custody badge

- **Evidence:** `dfs/modules/reporting/html_report.py:2528` — `chain_status` is read from
  `summary.custody_chain_status` (falling back to the entry-chain verdict). `case_record_status`,
  which `dfs/core/_case_reporting.py:323` computes by folding in the event-chain verdict, is read
  by nothing outside the tests: `git grep -n case_record_status` returns the producer, two tests
  and `CHANGELOG.md`.
- **Consequence:** a case whose own event log is broken (`case_record_status: invalid`) renders a
  custody badge that says `verified`, because the evidence bytes did hash correctly. The core module
  warns against exactly this conflation at `dfs/core/_case_reporting.py:283` and fixes it in the
  verdict; the render layer reintroduces it. A reader of the HTML report — the artifact an examiner
  hands over — cannot tell that the record was tampered with.
- **Confidence:** high — there is no consumer of the key, and the badge derivation is a single
  expression.
- **Impact / Effort / Risk:** 4 / 2 / 2
- **Proposed change:** render the record verdict beside the custody badge (a second badge, not a
  merged one — they answer different questions), and add `case_record_status` to the comparison
  integrity rows at `dfs/modules/reporting/context.py:1030` so a before/after comparison shows the
  trail changing state.
- **Verify with:** `pytest tests/unit/test_case_event_chain.py tests/unit/test_reporting_html.py`;
  add a case with a deleted event row and assert the rendered page contains `invalid` and not a
  bare `verified` badge.
- **Conductor track:** `the_record_verdict_must_reach_every_surface` (bugfix)

#### [improved] F-3: The APK secret scan has no decompressed-size ceiling

- **Evidence:** `dfs/modules/apk/secrets.py:239` — `data = z.read(name)` decompresses the whole
  entry into memory. `max_files=500` bounds how many entries are read; nothing bounds how large one
  is.
- **Consequence:** an APK is untrusted input by definition. A single deflated entry that expands to
  several gigabytes — trivially constructed, and the classic zip-bomb shape — exhausts the
  examiner's memory while scanning a suspect's app, taking down the run and the case in progress.
  The 500-entry cap reports itself correctly (that was the archived truncation track); the byte
  dimension has no equivalent.
- **Confidence:** high — `git grep -n "max_bytes\|getinfo\|file_size" dfs/modules/apk/secrets.py`
  returns nothing.
- **Impact / Effort / Risk:** 4 / 2 / 2
- **Proposed change:** read with `z.open(name)` and a bounded read of
  `min(file_size, MAX_ENTRY_BYTES)`, skip entries whose declared size exceeds the ceiling, and
  record each skip as an acquisition entry naming the entry and the ceiling — the same shape the
  file-count cap already uses.
- **Verify with:** `pytest tests/unit/test_apk_secrets.py tests/unit/test_apk_secrets_truncation.py`;
  add a test that builds an archive whose entry declares 1 GiB and asserts a skipped-entry record
  and no allocation of that size.
- **Conductor track:** `untrusted_inputs_must_be_bounded` (bugfix)

#### [improved] F-4: Text-mined DNS invents hostnames and misattributes answers

- **Evidence:** `dfs/modules/network/_pcap_dns.py:21` — `answer = answers[0] if answers else None`,
  where `answers` was collected from the *entire* text. Every query found in that text is then
  paired with that one answer. `dfs/modules/network/_pcap_dns.py:8` — `_DOMAIN` matches any
  `word.ext`, so `config.json`, `main.py` and `libfoo.so` are emitted as DNS queries.
- **Consequence:** the network section of a report contains DNS records that were never observed:
  a hostname paired with an unrelated IP, and file names presented as domains an app contacted. In
  a forensic report that is fabricated evidence, and it is reported with the same confidence as a
  decoded packet. Running the function on two queries and one answer also emits each host twice —
  once answered by `_DNS_HINT`, once unanswered by `_DOMAIN` — so the query count double-counts the
  hosts it did find.
- **Confidence:** high — both behaviours follow directly from three lines, and
  `tests/unit/test_network_parser.py` has no case with two queries and one answer.
- **Impact / Effort / Risk:** 4 / 2 / 2
- **Proposed change:** drop the global `answers[0]` fallback (an answer is only attributed when it
  appears in the same hint match), require a TLD-shaped suffix or a leading `www.`/known-scheme
  context for `_DOMAIN` matches, and mark text-mined records with `"source": "text"` — which the
  record already carries, so the report can render them separately.
- **Verify with:** `pytest tests/unit/test_network_parser.py
  tests/unit/test_network_parser_phase4.py`; add a text with `qname=a.example and qname=b.example
  answer=10.0.0.1` and assert neither record claims `10.0.0.1`.
- **Conductor track:** `text_mined_network_evidence_must_not_invent_hosts` (bugfix)

#### [improved] F-5: An exported custody document asserts verified with no verification

- **Evidence:** `kokertechdfs/exports.py:195` — `summary.get("verification") or {"status":
  "verified"}`. When the chain result carries no verification block, the exported document says
  `verified`.
- **Consequence:** the export path is the one that produces the artifact an examiner files. A
  missing or dropped verification block becomes an affirmative claim that the chain was checked.
  This is the same class of defect the archived evidence-integrity track removed from the report;
  the export adapter was not in scope there.
- **Confidence:** high — the fallback literal is unconditional.
- **Impact / Effort / Risk:** 3 / 1 / 1
- **Proposed change:** default to `{"status": "unknown"}` and only ever propagate a status that
  came from a verification run.
- **Verify with:** `pytest tests/gui/test_case_persistence.py`; add a unit test on
  `_chain_report_context` with a result lacking `chain_summary` and assert `unknown`.
- **Conductor track:** `the_record_verdict_must_reach_every_surface` (bugfix)

#### [improved] F-6: The DNS record list is capped at 150 without saying so

- **Evidence:** `dfs/modules/network/_pcap_dns.py:36` — `return out[:150]`; the caller at
  `dfs/modules/network/parser.py:207` appends the result and `summarize_dns_records` counts it.
- **Consequence:** a capture with 400 DNS queries reports `query_count: 150` and looks complete.
  This is a residual instance of the pattern the archived truncation track eliminated for captures,
  and the timeline code in the same repository already demonstrates the correct behaviour (cap the
  bars, report the remainder in the label).
- **Confidence:** high — the slice is unconditional and no caller knows about a cap.
- **Impact / Effort / Risk:** 3 / 1 / 1
- **Proposed change:** return the full list (or a `(records, truncated)` pair to match the existing
  `SecretScanResult` shape) and have `summarize_dns_records` emit `truncated: true` with the
  dropped count.
- **Verify with:** `pytest tests/unit/test_network_parser_status.py`; assert a text with 200
  distinct domains reports `truncated` and a named count.
- **Conductor track:** `text_mined_network_evidence_must_not_invent_hosts` (bugfix)

#### [improved] F-7: An unparseable audit line becomes a real-looking event

- **Evidence:** `dfs/core/_case_runtime.py:139` — a line that fails `json.loads` becomes
  `{"timestamp_utc": _utc_now(), "event_type": "raw", "message": line}`. The status that travels
  beside those events is a path check, not a read: `dfs/core/_case_runtime.py:91` returns
  `{"status": "ok"}` whenever the file exists, and the reader itself turns an `OSError` into `[]`
  at `dfs/core/_case_runtime.py:133`.
- **Consequence:** two distinct silent failures in the reader of the case's own audit trail. A
  corrupted row is presented as an event that happened *now*, with a fresh timestamp that sorts to
  the end of the timeline, and `event_type: raw` is the only hint. A file that exists but cannot be
  read is reported as `ok` with no events — the verdict says the log was read, and nothing read it.
  Both are the "failure reads as data" pattern this project has already fixed twice elsewhere.
- **Confidence:** high — the branch and the timestamps are explicit.
- **Impact / Effort / Risk:** 3 / 2 / 2
- **Proposed change:** emit `{"timestamp_utc": None, "event_type": "unparsed", "error": …,
  "line_number": index + 1, "message": line}` and have the reader return a `status`
  (`ok`/`truncated`/`unreadable`) alongside the events, mirroring `AuthLogRead`.
- **Verify with:** `pytest tests/unit/test_case_event_chain.py`; add a store file with one
  truncated JSON line and assert the reader reports `unparsed` with no timestamp.
- **Conductor track:** `the_audit_trail_shows_what_was_written` (bugfix)

#### [improved] F-8: `report integrity` cannot fail a pipeline

- **Evidence:** `dfs_headless_cli/report.py:434` — the command writes the report and echoes the
  path; there is no `--check`, no `--fail-on`, and no non-zero exit for any verdict.
- **Consequence:** the only CLI surface that answers "is this case still intact?" cannot be used as
  a gate — not in CI, not in a pre-handover script, not by an examiner who wants `echo $?`. The
  verdict is computed correctly and then thrown away, which is the same root cause as F-2 at the
  render layer and F-5 at the export layer.
- **Confidence:** high — the function body is 25 lines and ends with `click.echo`.
- **Impact / Effort / Risk:** 3 / 1 / 1
- **Proposed change:** add `--check` that exits 0 for `verified`, 1 for `unverified`, 2 for
  `invalid`, printing the advisory to stderr — the same exit convention the footprint check uses.
- **Verify with:** `dfs report integrity --case-dir <fixture> --check; echo $?` on an intact and a
  tampered case.
- **Conductor track:** `the_record_verdict_must_reach_every_surface` (bugfix)

#### [improved] F-9: `verified` for an inventory with nothing in it

- **Evidence:** `dfs/core/_case_reporting.py:274` — `custody_status = "verified"` is the `else` of
  a check for modified/missing/unreadable counts. A case with `artifact_count: 0` therefore reports
  `custody_chain_status: verified` with `verified_count: 0`.
- **Consequence:** "verified" is asserted over zero evidence. The summary is internally consistent
  (0 verified of 0), but the one word a reader scans is affirmative, and it is the same word used
  for a case whose 400 artifacts all hashed.
- **Confidence:** high — arithmetic is explicit; the verdict has no zero-case branch.
- **Impact / Effort / Risk:** 3 / 2 / 2
- **Proposed change:** add an `empty` state (or `unverified` with reason `no artifacts registered`)
  and let the advisory say the case has nothing to verify, rather than folding it into `verified`.
- **Verify with:** `pytest tests/unit/test_case_reporting_optimization.py`; add a fresh-case test
  asserting the verdict is not `verified`.
- **Conductor track:** `the_record_verdict_must_reach_every_surface` (bugfix)

#### [upgraded] F-10: A bundle can reference evidence outside the case and still verify

- **Evidence:** `dfs/core/_case_artifacts.py:358` — `stored_path = str(resolved.relative_to(
  case_dir.resolve()))`, with `except ValueError: stored_path = str(resolved)`. A path outside the
  case is accepted and recorded as an absolute path on the examiner's machine.
- **Consequence:** such a case verifies perfectly on the machine that registered it and cannot be
  verified anywhere else, because the manifest points at `C:/…` rather than into the bundle. Worse,
  a re-hash reads whatever is at that path *now*, so replacing the file outside the case silently
  changes what "verified" refers to. The case bundle is the product's unit of transfer; this makes
  a bundle that is not self-contained while still reporting `verified`.
- **Confidence:** medium — reachability depends on which callers pass outside paths (the pull paths
  copy in first, so this is the report/config output path, not the acquisition path).
- **Impact / Effort / Risk:** 3 / 3 / 3
- **Proposed change:** reject outside-case registration with an explicit error naming both paths
  (the acquisition paths already copy in, so nothing legitimate breaks), or copy the file into the
  case under `external/` and record the original location as metadata.
- **Verify with:** `pytest tests/unit/test_case_store.py tests/unit/test_case_integrity_custody.py`;
  add a registration from `tmp_path` outside the case and assert a named error.
- **Conductor track:** `a_case_bundle_must_be_self_contained` (refactor)

#### [new feature]

No `[new feature]` findings. The capability surface — scan, acquire, exploit, case, custody,
report, export — is covered by commands that exist; every gap this scan found is a surface that
exists and does not act on a verdict it already holds (F-2, F-5, F-8, F-9, F-11). Proposing new
commands before those five are closed would add surface to a system whose problem is that its
surfaces disagree.

#### [UI/GUI/UX/GUX] F-11: The GUI computes the auth-trail verdict and shows none of it

- **Evidence:** `kokertechdfs/auth_log.py:203` — the reader assigns `broken_at=index` when a record
  fails, and `AuthLogRead.status` distinguishes `ok`/`failed`/`missing`/`unreadable`. `git grep -n
  "broken_at\|AuthLogRead\|read_auth_log" -- kokertechdfs` returns only `auth_log.py` itself and one
  `append_auth_record` import in `ui/module_window.py`.
- **Consequence:** an examiner using the desktop app cannot see that the authorization trail is
  broken, or at which record. The verdict exists, is tested, and is unreachable from the surface the
  examiner works in — the same open limitation the 2026-10-20 rank-2 track recorded and deliberately
  did not wire.
- **Confidence:** high — no consumer exists in the package.
- **Impact / Effort / Risk:** 3 / 2 / 2
- **Proposed change:** surface `AuthLogRead.status` and `broken_at` in the case panel with an
  accessible status line (the pattern the flag control and the diagnostic worker already use), and
  include it in the export summary.
- **Verify with:** `pytest tests/gui/test_auth_log.py`; add a GUI test that a broken trail renders
  a non-`ok` status naming the record index.
- **Conductor track:** `the_record_verdict_must_reach_every_surface` (bugfix)

No visual, layout or accessibility defect survived review: the flag control's accessible name, the
completed-with-no-rows state and the case-switch Discard/Cancel flow were all re-checked against the
archived 2026-10-20 acceptance criteria and still hold. F-11 is a missing surface, not a design
defect, which is why its fix is the reuse of an existing control pattern.

---

## 7. Pass B — persona critiques

Personas run for this scan: principal maintainer, security & privacy auditor, performance &
resource engineer, product strategist, interface designer, domain operator. Each wrote without
seeing the others.

#### Persona: Principal maintainer — the person who inherits this in six months

**Unique finding** (raised by no other pass):
- **Evidence:** `dfs/core/_case_runtime.py:133` — `except OSError: return []` in the event reader,
  while `_runtime_session_log_status` (`dfs/core/_case_runtime.py:91`) answers `ok` from a
  `path.exists()` check alone. A permissions problem yields an empty event list and a verdict that
  says the log was read.
- **Consequence:** the caller cannot distinguish "this case logged nothing" from "I could not read
  this case's log". The core module goes to some trouble two files away to avoid exactly this
  (`AuthLogRead` has four states), so a maintainer will assume the reader does too.
- **Impact / Effort / Risk:** 3 / 2 / 2

**Disagreements with Pass A:**
| Pass A finding | This persona's position | Reasoning |
|---|---|---|
| F-9 (empty inventory → verified) | Over-rated | A case with zero artifacts is a vacuous truth, not a false claim; the advisory already says nothing was verified. Spending a state on it competes with F-2, which is the same word used where it *is* harmful. |

**What this lens explicitly cannot judge:** whether the GUI's visual hierarchy reads correctly, and
anything about live-device behaviour.

#### Persona: Security & privacy auditor

**Unique finding** (raised by no other pass):
- **Evidence:** `dfs/modules/credentials/_passkey_exports.py:26` — `sh_quote` escapes `'` and not
  `"`, while every caller embeds it in `su -c "cp {quoted} {quoted}"`
  (`dfs/modules/credentials/fido2.py:107`).
- **Consequence:** a path returned by `find` on a compromised device that contains `"` terminates
  the wrapper and the rest runs as root. It is narrow (the attacker must control a path on the
  device being examined, and they already have code execution there) but it is a root shell in a
  forensic tool, and the quoting function's name promises otherwise.
- **Impact / Effort / Risk:** 3 / 1 / 2

**Disagreements with Pass A:**
| Pass A finding | This persona's position | Reasoning |
|---|---|---|
| F-6 (150-record DNS cap) | Should be merged into F-4, not filed separately | Both are "text mining pretends to be capture decoding"; one fix in one function, and splitting them inflates the count of things to review. |

**What this lens explicitly cannot judge:** whether the passkey defect is exploitable on a specific
Android build, and the cryptographic strength of the custody chain (not examined here).

#### Persona: Performance & resource engineer

**Unique finding** (raised by no other pass):
- **Evidence:** `dfs/modules/credentials/fido2.py:119` — `final.write_bytes(local_tmp.read_bytes())`
  materialises the whole credential database in memory to copy it.
- **Consequence:** a large `Web Data` (hundreds of MB is unusual but possible) doubles peak memory
  for a copy that `shutil.copyfile` would stream. This is the same "unbounded read of a file whose
  size the tool did not choose" shape as F-3, one substrate over.
- **Impact / Effort / Risk:** 2 / 1 / 1

**Disagreements with Pass A:**
| Pass A finding | This persona's position | Reasoning |
|---|---|---|
| F-10 (outside-case artifact) | Tagged wrong | Calling it `[upgraded]` implies a quality tier change for the same capability; it is a scope decision (reject vs copy-in), and the effort/risk scores make it look like a refactor when it may be a one-line raise. |

**What this lens explicitly cannot judge:** whether 128 MiB artifacts and 400-query captures are
representative of this project's real workload — no production traces were available.

#### Persona: Product strategist

**Unique finding** (raised by no other pass):
- **Evidence:** `dfs_headless_cli/report.py:428` — case verification lives as
  `report integrity`, under the `report` group.
- **Consequence:** a user looking for "verify this case" looks under `case`, not under `report`;
  the command is discoverable only by someone who already knows it exists. F-8 (no exit code) hides
  it further, because it cannot be scripted into a workflow that would teach people it exists.
- **Impact / Effort / Risk:** 2 / 1 / 1

**Disagreements with Pass A:**
| Pass A finding | This persona's position | Reasoning |
|---|---|---|
| F-7 (fabricated timestamp) | Over-scoped | The valuable half is `event_type: unparsed` and a line number; a reader-status refactor is a separate decision. Ship the label first. |

**What this lens explicitly cannot judge:** market fit, pricing, and whether examiners or incident
responders are the primary buyer.

#### Persona: Interface designer (UI · GUI · UX · GUX)

**Unique finding** (raised by no other pass):
- **Evidence:** `dfs_headless_cli/report.py:168` — the text renderer prints "Audit trail:
  {event_chain_status}" but never `case_record_status`, so even the human-readable integrity report
  omits the verdict the core computes.
- **Consequence:** three surfaces (HTML badge, comparison rows, CLI text) each show part of the
  record's state and none shows the answer to "is this case's record intact?". The inconsistency is
  worse than a missing field, because each surface looks authoritative on its own.
- **Impact / Effort / Risk:** 3 / 1 / 1

**Disagreements with Pass A:**
| Pass A finding | This persona's position | Reasoning |
|---|---|---|
| F-1 (passkey residue) | Impact 4 is too high | If `adb pull` failed, the `cp` on the device may well have failed too (full `/sdcard`, permissions, SELinux), so the residue is likely rarer than the flow suggests. Keep the fix; lower the claim. |

**What this lens explicitly cannot judge:** Qt rendering on high-DPI displays, screen-reader
behaviour, and anything about the CLI's visual output beyond its text.

#### Persona: Domain operator (the examiner who files the report)

**Unique finding** (raised by no other pass):
- **Evidence:** `dfs_headless_cli/report.py:451` — every run of `report integrity` registers its own
  output as a `report-integrity` artifact in the case it just verified.
- **Consequence:** running verification twice grows the inventory and changes `artifact_count`, so
  the number an examiner quotes as "evidence items collected" includes the verification reports
  themselves. The counts are correct, the label is not.
- **Impact / Effort / Risk:** 2 / 1 / 1

**Disagreements with Pass A:**
| Pass A finding | This persona's position | Reasoning |
|---|---|---|
| F-3 (APK byte cap) | The threat is narrower than stated | APKs arrive via `adb pull` from the device, so the hostile-input argument applies to analyst-supplied files (a tip, a download) rather than to the acquisition path. Still worth the cap; the consequence paragraph overstates the common case. |

**What this lens explicitly cannot judge:** chain-of-custody law in any specific jurisdiction, and
the correctness of the report's technical conclusions.

---

## 8. Pass C — synthesis (the critique of the critique)

### 8.1 Deduplication

Six independent passes converged on one root cause with five faces:

> **A verdict is computed in `dfs/core`, and every surface that presents it re-derives or drops
> part of it.**

F-2 (HTML badge), F-8 (`report integrity` exit 0), F-9 (empty inventory → verified), F-5 (export
default) and the interface persona's text-renderer finding are the same defect at four render sites
plus one CLI. They are kept as separate records because they are separate edits with separate
tests, but they are merged into a single track, and a reviewer touching one should check the other
four.

F-4 and F-6 were merged by the security persona and kept separate here: the fixes touch the same
function but different lines (attribution vs cap), and merging them would leave whichever half
loses a test uncovered. F-3 and the performance persona's copy finding are one shape
(unbounded read of a file the tool did not author); F-3 keeps the higher score because the input is
hostile by definition.

### 8.2 Contradictions and resolutions

| Contradiction | Position A | Position B | Resolution and why |
|---|---|---|---|
| Is `verified` over an empty inventory a defect? (F-9) | Pass A: yes, the word is affirmative | Maintainer: vacuous truth, over-rated | **Kept as a defect, effort raised to 2.** The project's own test suite treats this class as a defect (`test_case_event_chain.py` asserts `unverified` when the trail is missing *even though no artifact is at fault*), so the empty case is an inconsistency with the project's stated rule, not a stylistic preference. |
| How likely is the passkey residue? (F-1) | Pass A: impact 4 | Interface persona: the `cp` probably failed too | **Impact stays at 4, probability noted.** The `cp` succeeds on a device where `/sdcard` is writable but the pull fails on a transient USB error — the pull is the network/USB half, not the device half. Effort 1 makes the disagreement academic: the fix is worth doing at any probability. |
| Is F-10 `[upgraded]` or a one-line raise? | Pass A: `[upgraded]`, effort 3 | Performance persona: it is a scope decision | **Kept `[upgraded]`, effort lowered to 2.** Reading the callers, the acquisition paths already copy in, so the change is a guard plus a test, not a re-architecture. The tag stays because the bundle's transferability — its stated purpose — changes class. |
| Should F-4 and F-6 ship as one track? | Security persona: yes | Pass A: separate findings | **One track, two phases.** They are one review unit (one function, one behaviour: "text mining must not overstate") and two code changes. |

### 8.3 Blind spots — what every pass missed

Checked the mechanical surfaces against the findings; these were not accounted for:

- **CRLF-only files (155)** are accounted for by no finding, and that is deliberate: `.gitattributes`
  makes it a policy choice, and no test or comparison in the tree depends on LF. Recorded as a
  hygiene number, not a finding.
- **The `AGENTS.md` template that was never filled** (§3.4) is a documentation gap no persona
  claimed, because each assumed another reader would. It is the cheapest fix in this report
  (minutes) and the highest leverage for the next agent — recorded here as a blind spot rather than
  a finding because it changes no behaviour.
- **`fido2.py`'s `maxdepth 5` and `limit=200`** were found by the pico pass, not by any persona:
  everyone reasoned about the pull, nobody about the discovery. A passkey store outside depth 5
  reads as "no artifacts", which is the failure this project keeps fixing elsewhere.
- **`dfs/core/custody.py`'s process-global ledger** is written by `device.py` and read by nothing
  but `dump_log`, which is called only by the module's own docstring example. Dead state, no
  finding, but it will confuse the next person who looks for the custody record.

### 8.4 Ranked best options

Ranked by impact ÷ (effort × risk), then confidence. Ties are broken by "how badly does this
mislead a reader of the artifact".

| Rank | Option | Tag | Impact | Effort | Risk | Confidence | Depends on |
|---|---|---|---|---|---|---|---|
| 1 | Passkey cleanup in a `finally`, with a recorded cleanup failure | `[improved]` | 4 | 1 | 1 | high | — |
| 2 | `report integrity --check` exits 0/1/2 by verdict | `[improved]` | 3 | 1 | 1 | high | — |
| 3 | Export defaults to `unknown`, never `verified` | `[improved]` | 3 | 1 | 1 | high | — |
| 4 | DNS text mining: attribution and cap, both reported | `[improved]` | 4 | 2 | 2 | high | — |
| 5 | Render the record verdict on the badge, the comparison rows and the text report | `[improved]` | 4 | 2 | 2 | high | rank 2 (shared track) |
| 6 | Byte ceiling on APK archive reads | `[improved]` | 4 | 2 | 2 | high | — |
| 7 | Empty inventory is not `verified` | `[improved]` | 3 | 2 | 2 | high | rank 5 (shared track) |
| 8 | Audit reader: `unparsed` event and an unreadable status | `[improved]` | 3 | 2 | 2 | high | — |
| 9 | GUI shows `AuthLogRead.status` / `broken_at` | `[UI/GUI/UX/GUX]` | 3 | 2 | 2 | high | rank 5 (shared track) |
| 10 | Reject or copy in outside-case artifacts | `[upgraded]` | 3 | 2 | 3 | medium | — |

The rank order is not the execution order. Execution order is recommended as
**1 → 2 → 3 → 5 → 7 → 9 → 4 → 6 → 8 → 10**: the three one-line verdict fixes first (they are the
same track and the cheapest way to stop the tool overstating), then the render surfaces, then the
input-bounding work, then the bundle-scope change, which is the only one that changes what a
caller may do.

### 8.5 Rejected options, and why

- **A `case verify` command.** Rejected: `report integrity` already exists with the right verdict
  and the wrong exit code (F-8). A second command would split discovery further; the product
  strategist's finding is the argument against it.
- **Making `custody_chain_status` fold in the event chain again.** Rejected: the archived
  evidence-integrity track separated them deliberately, and the comment at
  `dfs/core/_case_reporting.py:283` explains why (a lost event row is not a tampered artifact). The
  fix is to *show* both, not to merge them.
- **Applying `.gitattributes` normalisation across all 155 CRLF files.** Rejected for now: it would
  rewrite the whole tree in one commit for a cosmetic gain, and the repository has no remote to
  recover a bad rewrite from.
- **A byte cap on `z.read` implemented as a `try/except MemoryError`.** Rejected: `MemoryError` on
  a decompression bomb can take the process down before the handler runs, and it reports nothing
  about which entry was skipped.
- **Replacing the text-mined DNS heuristic with a proper mDNS payload parser.** Rejected: the
  capture decoder (`dfs-core/src/pcap.rs`) already handles real DNS; the text miner exists for
  plain-text logs. Fixing its honesty (F-4) is the correct scope; replacing it is a different
  feature.

---

## 9. Conductor handoff

Conductor is installed: `conductor/tracks.md` exists with an empty Active Tracks section,
`conductor/tracks/` is empty, fourteen tracks are archived across two scan sets, and
`conductor/product-guidelines.md` and `conductor/tech-stack.md` are present. Proposed set — **six
tracks**, in execution order:

| # | Track | Type | Findings | Phases | Goal |
|---|---|---|---|---|---|
| 1 | `passkey_pull_cleanup_leaves_device_copies` | bugfix | F-1 | 1 | No path leaves credential material on the examined device. |
| 2 | `the_record_verdict_must_reach_every_surface` | bugfix | F-2, F-5, F-8, F-9, F-11 | 2 | Every surface that shows a case's integrity shows the record verdict too, and the CLI can fail on it. |
| 3 | `text_mined_network_evidence_must_not_invent_hosts` | bugfix | F-4, F-6 | 2 | Text-mined DNS attributes answers only where observed, and reports its cap. |
| 4 | `untrusted_inputs_must_be_bounded` | bugfix | F-3 | 1 | No entry of a hostile archive is decompressed beyond a stated ceiling. |
| 5 | `the_audit_trail_shows_what_was_written` | bugfix | F-7 | 1 | An unparseable or unreadable trail is reported as such, never as events. |
| 6 | `a_case_bundle_must_be_self_contained` | refactor | F-10 | 1 | A registered artifact lives inside the case or is refused by name. |

Every phase in these tracks ends with a manual-verification checkpoint, per the convention in
`conductor/workflow.md`.

**Nothing has been scaffolded.** Creating tracks edits the project's own registry, so this scan
waits for an explicit choice of which of the six to open — and in which order, if the recommended
order is not the one wanted.

---

## 10. Verification appendix

| Claim in this report | How to reproduce |
|---|---|
| Coverage numbers (1048 files / 171.8 MB / 9,227,123 chars) | `python .agents/skills/project-xray-deep-scan-triscale-audit/scripts/xray_sweep.py --root . --out _xray_scan` |
| F-2: nothing reads `case_record_status` | `git grep -n case_record_status` — producer, two tests, `CHANGELOG.md`; no renderer |
| F-3: no byte cap in the APK scan | `git grep -n "max_bytes\|getinfo\|file_size" dfs/modules/apk/secrets.py` — no matches |
| F-4: the DNS answer is global | `sed -n '12,36p' dfs/modules/network/_pcap_dns.py` |
| F-5: the export fallback | `sed -n '190,197p' kokertechdfs/exports.py` |
| F-8: `report integrity` has no exit code | `sed -n '428,458p' dfs_headless_cli/report.py` |
| F-11: no GUI consumer of the auth verdict | `git grep -n "broken_at\|AuthLogRead" -- kokertechdfs` — `auth_log.py` only |
| F-4, F-5, F-6 behaviour, executed at HEAD | `.venv/Scripts/python.exe` calling `_chain_report_context` and `extract_dns_records` — 2026-10-21: export with no `chain_summary` returned `{'status': 'verified'}`; two `qname=` queries plus one `answer=` both received `10.0.0.1` and were re-emitted unanswered; 200 distinct queries returned 150 records |
| Tests still green at HEAD | `python scripts/check_python_floor.py` and `python -m pytest -m "not integration"` (measured 2026-10-20: 1,718 passed, 1 skipped) |

**Scan limits and honest caveats:** this scan read ~45 of 737 Tier-1 files semantically and profiled
the rest mechanically; the findings are therefore concentrated in the case, reporting, network,
credentials, exploitation and GUI paths, and a defect of the same class could exist in
`dfs/modules/runtime/`, `dfs/modules/apk/*` beyond `secrets.py`, or `dfs-tui` without appearing
here. Nothing that needs a live device, a Frida-instrumented process or a real capture was executed,
so every finding is a static-reading finding except the test/coverage numbers, which are inherited
from the 2026-10-20 measurement recorded in `conductor/tracks.md`. CI has never run: the repository
has no remote, so no workflow result in this report is a CI result.
