# Project X-Ray Scan Report — Dfs

| | |
|---|---|
| **Project** | `C:/Projects/Dfs` |
| **Scan date** | 2026-11-05 (sweep generated 2026-11-04T17:51Z) |
| **Git state** | `60d9fc1` on `main`, clean tree, no remote configured |
| **Scanner** | project-xray-deep-scan-triscale-audit — `xray_sweep.py` v1.1.0 (schema `xray-sweep/1`) |
| **Raw artifacts** | `_xray_scan/inventory.json`, `_xray_scan/digest.md`, `_xray_scan/files.tsv`, `_xray_scan/pass-a.md`, `_xray_scan/persona-*.md`, `_xray_scan/micro-*.md` |
| **Scales run** | macro _(whole tree)_ · micro _(every file)_ · pico _(character level)_ |
| **Passes run** | A critique · B persona critiques (5) · C synthesis |
| **Conductor** | installed — `conductor/product.md`, `tech-stack.md`, `tracks.md`, `workflow.md`; the 2026-10-31 set is **2 open, 5 landed** (only manual checkpoints unchecked), and every 2026-11-01 advisory track is complete |

---

## 0. How to read this report

- **Findings** are tagged: `[improved]` existing behaviour made better · `[upgraded]`
  same capability raised to a materially better tier · `[new feature]` capability that
  does not exist · `[UI/GUI/UX/GUX]` interface layer.
- Every finding carries `evidence (file:line)`, `consequence`, `confidence`,
  `impact/effort/risk` and a `verify with` command. A finding without evidence was
  removed, not softened. Every citation in this report was resolved against the tree
  at `60d9fc1` by `check_report_citations.py` (see §10).
- **Nothing in this report was executed against the product.** It is a read-only scan:
  no test suite, no `cargo test`, no live device, no GUI drive. Where a finding depends
  on runtime behaviour, that is stated in its confidence line.
- Score meanings — **impact** 1 (marginal) to 5 (users blocked or data at risk);
  **effort** 1 (hours) to 5 (weeks); **risk** 1 (isolated, reversible) to 5 (touches
  core behaviour or user data).
- This is the fifth scan of this tree (2026-10-16, 20, 21, 31, and this one). It does
  **not** re-litigate the archived tracks or the two still-open ones; §8.5 lists what
  was deliberately left alone and where each carried defect is now tracked.

---

## 1. Executive summary

| # | Finding | Tag | Impact | Effort | Confidence |
|---|---|---|---|---|---|
| 1 | `dfs analyze evidence` drops the `failed_files` list the forensics registry now returns, so a truncated artifact is reported as a clean directory and exit 0 | improved | 4 | 1 | high |
| 2 | The examiner's RSA signing key is created `0644` unencrypted, and its `.asc` signature is raw binary although `armor: true` is reported | improved | 4 | 1 | high |
| 3 | A Bluetooth dry run, and a live "is it vulnerable?" check, both report `AccessLevel.SHELL` with `shell_access=True` | improved | 4 | 1 | high |
| 4 | A rogue AP starts dnsmasq with `192.0.2.1100` (not an address), discards the result, and reports `RUNNING` | improved | 4 | 1 | high |
| 5 | One unrelated `.tsv` makes a dump "ALEAPP output" and skips every registered parser, so SMS and contacts vanish without a failure record | improved | 4 | 2 | high |
| 6 | An event with no timestamp is dated by the mtime of the JSON copy in the case, and sorts as the newest observation | improved | 4 | 2 | high |
| 7 | Endpoint discovery cross-products every `Host:` header with every request line, inventing endpoints nobody requested | improved | 4 | 2 | high |
| 8 | A manifest artifact path containing `..` is hashed and zipped as if it were inside the case, so a bundle can carry another case's bytes and call them `verified` | improved | 3 | 1 | high |
| 9 | A wordlist line that fails UTF-8 decoding is published as "the PIN is not in this list" | improved | 3 | 2 | high |
| 10 | The GUI writes report exports into `<case>/exports`, which the bundle does not ship, while the CLI writes into `reports/` and registers | UI | 3 | 1 | high |

**The one thing to fix first:** the `analyze evidence` failure channel (row 1) — because
it is the product's own stated correctness property (`AGENTS.md` rule 4) broken on the
surface an operator is most likely to script, and the thing it needs to pass already
exists one call away: `parse_directory_as_aleapp` accepts `failed_files` today.

---

## 2. Coverage ledger

Reported straight from the sweep, never estimated.

| Tier | Meaning | Files | Bytes | Semantic reading |
|---|---|---|---|---|
| 1 | authored source | 777 | 6.2 MB | ~150 files read in full or in the cited windows across six area passes |
| 2 | docs, config, tests, generated text | 416 | 3.5 MB | targeted: manifests, CI, packaging, templates (greps), two guard tests |
| 3 | binary, vendored, oversized | 37 | 1.1 MB | inventory only |
| — | **total walked** | **1230** | **10.8 MB** | |

- Characters profiled character-by-character: **10,108,272** across **244,538** lines.
- File set: **git** (`--file-set tracked`). Ignored trees (`.venv`, `target`, `dist`,
  `node_modules`, `_xray_scan`) were never counted, so no authored tree was skipped by
  the bulk-dir filter; the largest content-skipped item is `uv.lock` (641 KB, generated).
- **Files read semantically:** six area passes, then coordinator re-reads of every
  finding's cited lines. Full reads: all 46 modules of `dfs/core/`; the forensics,
  network, intelligence and reporting cores listed in `_xray_scan/micro-dfs-modules-forensics.md`;
  the exploitation/extraction files named in `_xray_scan/micro-dfs-modules-exploitation.md`;
  `kokertechdfs/{workers,exports,bridge,app,launcher,auth_log}.py` and the UI files
  listed in `_xray_scan/micro-kokertechdfs.md`; the CLI files listed in
  `_xray_scan/micro-dfs-headless-cli.md`; the Rust files listed in
  `_xray_scan/micro-rust.md`.
- **Files profiled mechanically only:** ~1,080, dominated by `conductor/` (359 files of
  project history), `tests/` (291), and the parts of Tier 1 each area pass names as not read.
- **Not covered semantically at all, and why:**
  - `tests/` — read only where a finding depended on a test (`test_close_does_not_block_the_event_loop.py`,
    `test_export_runs_off_the_gui_thread.py`). The suite is the project's own claim about
    itself; auditing it is a separate job.
  - `conductor/archive/` — the archived plans are history. Two were consulted for a claim
    this scan contradicts (§8.2); a claim-by-claim re-audit of the archive is its own piece of work.
  - `dfs/modules/apk/decompile*.py`, `dfs/modules/runtime/*`, `dfs/modules/credentials/{pin,password,gesture,fido2}.py`,
    most of `bluetooth/` and `zeroclick/`, `dfs/modules/reporting/context.py` (windows only),
    `html_report.py` and the HTML templates (greps only), `dfs-tui` `pcap.rs`/`crypto.rs`/`catalog/`/`ui/panels.rs`.
  - `scripts/Dfs.psm1` (the PowerShell surface) — indexed, not read this pass.

---

## 3. Macro scan

### 3.1 Shape and architecture

One engine, five surfaces. `dfs/` (243 files, 2.4 MB) is the Python engine — core case
record, extraction, forensics, exploitation, reporting. `dfs-core/` (57 files) is the
native extension built by maturin as `dfs.dfs_core`; `dfs-tui/` (93 files) is a Ratatui
front end over the same callback layer; `dfs_headless_cli/` (65) is the Click CLI;
`kokertechdfs/` (58, 1.6 MB) is the PySide6 desktop shell; `scripts/Dfs.psm1` is a
PowerShell wrapper.

The mass is unusual and worth naming: **`conductor/` is 359 files and 1.3 MB — more
files than the engine's core and more bytes than `dfs-core/` and `dfs_headless_cli/`
combined.** This project's written record is a first-class artifact, which is why its
drift is a finding class of its own (§7, maintainer) and why the marker count below is
inflated by scan reports citing markers.

The architecture is honest about its seam: Python↔Rust is a 52-function contract pinned
by `dfs/dfs_core.pyi`, and the capability/field catalog is generated with `--check`
guards. That is the strongest structural feature in the tree.

### 3.2 Dependencies and build

`uv.lock` (641 KB) and two `Cargo.lock` files are committed; `maturin.toml` builds the
extension; `pyproject.toml` declares `requires-python = ">=3.12"` while the working venv
is 3.14 — a floor that is checked by `scripts/check_python_floor.py` rather than assumed.
`packaging/dfs.spec` and `packaging/kokertechdfs.spec` are the frozen builds. CI runs
both `.github/workflows/ci.yml` and `fuzz.yml`; a fuzz corpus is committed with a drift guard.

The build surface has no lockfile problem and no missing-manifest problem. Its one
recurring risk is packaging: `dfs/templates/*.html` are required at runtime and were
historically only conditionally bundled — that was fixed and pinned (`tests/unit/test_packaging_specs.py`).

### 3.3 Tests and CI

291 files under `tests/`, ~1.9 MB, 312 files detected as test-suspect. The suite is
partitioned by marker (`gui`, `integration`) and a Python 3.12 floor gate exists for the
reason the repo documents: GUI thread failures only surface when the whole tree runs in
one interpreter.

The mechanical test-gap signal says **200 Tier-1 source files have a name that appears
nowhere in a test path**, led by `dfs-core/fuzz/fuzz_targets/*` and `dfs-core/src/binary.rs`.
That signal is a heuristic — it cannot see a fixture, a subprocess, or a public-API
import — and this project already documents the manual tag (`# covers:`) for exactly
that blind spot. Read it as "200 files whose breakage no test would name", not as 200
untested files.

### 3.4 Documentation and repo hygiene

267 markdown files; `CHANGELOG.md` alone is 146 KB. The living docs are guarded by
`scripts/check_doc_paths.py` and `scripts/check_agent_assets.py` — a level of discipline
most projects do not have, and the reason the doc findings in this report are about
*content* rather than broken paths.

Hygiene: 129 CRLF-only files, 9 files with no final newline, 1 file mixing tabs into a
space-indented tree (`java-bridge-preamble.js`, generated). 238 source files carry an em
dash or other non-ASCII punctuation — overwhelmingly in prose comments, which is
harmless; the report separates that from the dangerous case in §5.1.

### 3.5 Security posture

24 credential-shaped hits, and **none is a live secret**. Verified by hand: the three in
source are a detection pattern (`dfs/modules/apk/_code_signals.py:104`, a static-IV
matcher), a BLE service UUID (`dfs/modules/exploitation/bluetooth/gatt.py:95`), and a WAL
salt constant in a fixture (`tests/fixtures/sqlite_wal.py:22`). The rest are deliberate
test fixtures for the secret scanner (`tests/unit/test_apk_secrets.py`) or prose in
reports and specs. No value is reproduced here.

The real security findings this scan produced are not pattern matches but permission and
truth defects: the signing key's mode and armour (N-4), a wordlist sandbox that fails
open (N-8), and a case-integrity check that accepts a path escaping the case (N-14).

---

## 4. Micro scan — every file

### 4.1 Per-area findings

#### Area: `dfs/` (243 files) — case record, execution, extraction

| File | Finding | Tag | Impact |
|---|---|---|---|
| `dfs/modules/forensics/aleapp_compat.py` | `.tsv` suffix is an ALEAPP marker; one stray TSV disables every registered parser | improved | 4 |
| `dfs/modules/forensics/artifacts.py` | `imported.get("artifacts") or iter_registered_artifacts(...)` short-circuits the registry | improved | 4 |
| `dfs/modules/forensics/timeline.py` | `fallback_ts_ms` places untimed records at the case file's mtime | improved | 4 |
| `dfs/modules/network/api_discovery.py` | hosts × paths cross-product invents endpoints | improved | 4 |
| `dfs/modules/reporting/chain_of_custody.py` | key written `0644`; `.asc` is raw PSS; a missing file keeps its recorded hash | improved | 4 |
| `dfs_headless_cli/analyze.py` | `failed_files` not passed; parse failure reads as clean | improved | 4 |
| `dfs/modules/exploitation/bluetooth/exploits/__init__.py` | dry run and a detection both claim `SHELL` | improved | 4 |
| `dfs/modules/exploitation/wifi/rogue_ap.py` | invalid DHCP range, discarded dnsmasq result, `RUNNING` | improved | 4 |
| `dfs/modules/extraction/sms.py` | exhausted schema ladder returns `[]` | improved | 4 |
| `dfs/core/_adb_device_queries.py` | `getprop` `{}` means both "empty" and "unparsable" | improved | 3 |
| `dfs/core/_case_reporting.py` | relative `..` path escapes the case in inventory and bundle | improved | 3 |
| `dfs/modules/reporting/context.py` | five network analyses summed as case-wide | upgraded | 3 |

Full records in §6. Two channels in `_artifact_registry.py` remain unchecked for the
same failure-as-absence rule the 1.4.1 fix closed for registered families (app-data and
protobuf files); they are recorded in `_xray_scan/micro-dfs-modules-forensics.md` and are
a one-line-per-file extension of the archived F-1 pattern.

#### Area: `dfs_headless_cli/` (65 files)

| File | Finding | Tag | Impact |
|---|---|---|---|
| `dfs_headless_cli/analyze.py` | parse failure dropped (N-5) | improved | 4 |
| `dfs_headless_cli/_tui_callback_report.py` | corrupt payload widened to the case; mistyped dir written into | improved | 4 |
| `dfs_headless_cli/report.py` | `--format pdf` exits 0 with no PDF; `--artifacts` read in locale encoding | improved | 2 |
| `dfs_headless_cli/forensics.py` | `--max-matches` has no floor and `0` means two different things per surface | improved | 3 |
| `dfs_headless_cli/_tui_callback_helpers.py` | `config.load` reports success for an unreadable config | improved | 3 |

#### Area: `kokertechdfs/` (58 files) — the desktop shell

| File | Finding | Tag | Impact |
|---|---|---|---|
| `kokertechdfs/ui/main_window.py` | project switch sets `_active_case` without `_apply_active_case` | UI | 3 |
| `kokertechdfs/exports.py` | GUI exports land in `exports/`, which the bundle does not ship | UI | 3 |
| `kokertechdfs/exports.py` | any result with `evidence_count` renders as a chain-of-custody document | UI | 3 |
| `kokertechdfs/ui/module_window.py` | `wait_for_export()` joins an unpumped thread, twice | UI | 3 |
| `kokertechdfs/ui/main_window.py` | quick-action results matched by action id; one idle lane stops the drain | UI | 3 |
| `kokertechdfs/ui/case_browser.py` | scans every manifest on the UI thread; hides the unparseable ones | UI | 2 |
| `kokertechdfs/ui/status_bar.py` | one message slot, so a persistent error is erased by the next message | UI | 3 |
| `kokertechdfs/launcher.py` | a failed engine load renders as an empty catalog, with no sink in a frozen build | improved | 3 |

#### Area: Rust — `dfs-core/` (57) and `dfs-tui/` (93)

| File | Finding | Tag | Impact |
|---|---|---|---|
| `dfs-core/src/bruteforce.rs` | undecodable wordlist line becomes "not found" | improved | 3 |
| `dfs-core/src/bruteforce.rs` | `DFS_WORDLIST_ROOT` containment check skipped when either side fails to canonicalise | improved | 3 |
| `dfs-core/src/correlation.rs` | one malformed payload aborts the whole graph | improved | 3 |
| `dfs-core/src/correlation.rs` | `time_span` pools unix seconds with WebKit microseconds | improved | 3 |
| `dfs-core/src/network.rs` | IPv4 payload sliced past `total_len`; DNS compression reported as no question | improved | 2 |
| `dfs-core/src/binary.rs` | DEX header published without checking `file_size`/`header_size`/`endian_tag` | improved | 2 |
| `dfs-tui/src/lib.rs` | a second in-process session can never be interrupted | improved | 3 |

#### Area: `tests/`, `conductor/`, `scripts/`, `packaging/`

| File | Finding | Tag | Impact |
|---|---|---|---|
| `tests/gui/test_close_does_not_block_the_event_loop.py` | green on the lane path while `module_window.py:772` joins the export thread unpumped | UI | 3 |
| `conductor/tracks/disclose_every_forensics_cap_20261031/spec.md` | open track (19/19 phases); criterion 3 (`undated_item_count` true count) unimplemented, code still stops at 20 | improved | 3 |
| `conductor/tracks.md` | the 2026-10-31 section still says "7 open of 8" while five of those plans are landed (1–3 unchecked manual steps each) | improved | 2 |
| `docs/USER_MANUAL.md` | repeats the false claim that `undated_item_count` is the true count | improved | 3 |
| `dfs/core/_case_reporting.py` | a docstring describing outside-path registration that now raises | improved | 1 |
| `dfs/modules/forensics/timeline.py` | docstring claims "the true count" while the inner cap is 20 per source | improved | 3 |

### 4.2 Files with no findings

The engine's own strongest surfaces came back clean and are named so a later pass does
not re-open them: `dfs/modules/forensics/recovery.py` (WAL header, magic, version,
per-frame checksums and a named stop — verified after `60d9fc1`), `_pcap_dns.py`,
`dfs/core/path_safety.py`, `dfs/core/hashing.py`, `dfs/core/custody.py`'s sealing path,
`dfs/modules/exploitation/authorization.py`, `dfs/modules/extraction/_provider_query.py`
(failure vs empty kept separate), `dfs/modules/apk/static_analysis.py` (platform defaults
now emitted with `defaulted: true`), `dfs/modules/forensics/snapshot.py`, and
`dfs/modules/reporting/pdf_report.py` (the HTML fallback is announced, not hidden).

### 4.3 Mechanical signals worth acting on

- **Test-gap signal:** 200 Tier-1 files named nowhere in a test path. Highest-value first:
  `dfs-core/src/binary.rs`, `dfs-core/src/fuzz_api.rs`, `dfs-core/src/exploit/packet.rs`,
  then the five `fuzz_targets/*`. Treat as a pointer, not a verdict.
- **Duplicate content:** 1 hash group, ~169 B — 14 copies of a 13-byte `__init__.py`.
  Nothing to act on.
- **Marker debt:** 37 `WARNING`, 10 `BUG`, 7 `NOTE`, 6 `FIXME`, 5 `TODO`, 5 `HACK`,
  3 `XXX`, 3 `SAFETY`, 2 `OPTIMIZE`, 2 `REFACTOR`, 2 `DEPRECATED`. The "notable sites"
  the sweep lists are all inside previous `SCAN_REPORT_*.md` files — the scanner is
  counting reports that quote markers, which inflates the total by at least 8 hits.

---

## 5. Pico scan — characters, symbols, numbers

### 5.1 Character-level anomalies

| Category | Files | Interpretation |
|---|---|---|
| Invisible / bidi codepoints | 0 | none — no hidden code |
| Homoglyphs in identifiers | 0 | none — no Cyrillic/Greek look-alikes |
| Smart quotes / NBSP / dashes in source | 238 | `.md` 56, `.py` 43, `.rs` 17; overwhelmingly em dashes in prose comments. Dangerous only inside a compared string, regex or shell command; a spot check of the Rust/Python hits found comments, not literals |
| Mixed or CRLF-only line endings | 129 CRLF-only, 0 mixed | a whole-file-diff hazard on Windows, mostly docs; `version.py`'s text-mode rewrite is the known cause and is carried from the previous scan |
| BOM | 0 | none |
| Missing final newline / trailing whitespace | 9 / 6 | cosmetic, no parser risk |
| Mixed tab and space indentation | 1 | `dfs/modules/runtime/_bridge/java-bridge-preamble.js` (generated, 5 tab lines in 9,907) |
| Generated / minified | 103 | includes the four previous scan reports and the generated Python catalogs — expected, not debt |
| Undecodable | 1 | `tests/fixtures/wifi/eap4_way.cap` — a binary capture fixture, correctly binary |

### 5.2 Symbol-level findings

- **332 `except` bodies that catch broadly** (`python.broad_except`). Not a finding by
  itself — this codebase's rule is that a catch must still produce a *named* result. The
  12 that break that rule are the ones reported here (N-5, N-6, N-12, N-24).
- **130 `rust.expect`, 112 `rust.unwrap`, 45 `panic`.** Spot sampling found the
  production `unwrap`s in `exploit/{packet,scanner,handshake}.rs` are inside `#[cfg(test)]`;
  the ones that can panic on untrusted input are in the fuzz surface, which is the right
  place for them.
- **77 `pass_stub`** — protocol/interface methods with empty bodies; the exploitation
  package's use is deliberate (capability probing), not dead code.
- **17 `rust.allow_attr`** — each one is a place rustc's warning was declined; not
  reviewed this pass.
- **104 `print_call`** in Python — concentrated in the CLI, where printing is the contract.

### 5.3 Number-level findings

| Constant | Where | Problem |
|---|---|---|
| `192.0.2.1100` | `dfs/modules/exploitation/wifi/rogue_ap.py:296` | not an IPv4 address; dnsmasq refuses it (N-11) |
| 20 (per-source) | `dfs/modules/forensics/timeline.py:393` | inner cap under a "true count" claim; also in the open cap track |
| 5 | `dfs/modules/reporting/context.py:419` | analyses sliced, then summed as case-wide (N-16) |
| `*4` | `dfs/modules/forensics/sqlite_analyzer.py:93` | object/index counts sampled at 4× the table cap, no flag |
| 20 texts | `dfs/modules/network/api_discovery.py:61` | endpoint scan consults the first 20 payload texts, undisclosed |
| 4096 bytes | `dfs/modules/apk/_decompile_dex.py:22` | DEX header parsed from a prefix; `file_size` never compared |
| 8 (depth) | `dfs/core/acquisition.py:49` | acquisition-failure walk stops at depth 8 but still reports `complete` |
| 2000 ms / 8000 ms / 5000 ms | `kokertechdfs/workers.py`, `export_orchestrator.py:266` | three waits in one close path; the lane wait pumps, the export join does not (N-20) |
| `max_suffix` (u32, unbounded) | `dfs-core/src/bruteforce.rs:170` | a mistyped number is an unbounded hash multiplier with no cancel |
| 99,999,999 vs "10,000,000" | `dfs-core/src/exploit/wps.rs` | message disagrees with the constant by an order of magnitude; carried from 2026-10-31 |

---

## 6. Pass A — comprehensive critique

#### [improved]

#### F-1: One stray `.tsv` makes a whole dump "ALEAPP output" and skips every registered parser
- **Evidence:** `dfs/modules/forensics/aleapp_compat.py:21` — a file whose suffix is `.tsv` is an ALEAPP marker; `dfs/modules/forensics/artifacts.py:71` — `rows = imported.get("artifacts") or iter_registered_artifacts(...)`.
- **Consequence:** a dump holding `sms.json`, `contacts.json` and one unrelated `.tsv` takes the TSV branch; the TSV yields at least one row, so the registry never runs. SMS and contacts disappear from `artifacts` and from `failed_files`, and `artifact_count` reads as the dump's whole content.
- **Confidence:** high (both branches read; the `or` is the entire mechanism). **Impact / Effort / Risk:** 4 / 2 / 2.
- **Proposed change:** make ALEAPP detection positive (a LAVA marker file, or a TSV whose header matches a known ALEAPP family) instead of "any TSV anywhere"; when the registry is skipped, say so in `summary`.
- **Verify with:** `pytest tests/unit -k aleapp` with a fixture holding `sms.json` and a one-row `.tsv`; assert an `android-sms` artifact exists today — it does not.
- **Conductor track:** `detect_aleapp_positively` (bugfix)

#### F-2: An event with no timestamp is placed on the timeline at acquisition time
- **Evidence:** `dfs/modules/forensics/timeline.py:219` passes `fallback_ts_ms=fallback_file_ts_ms(path)`; `dfs/modules/forensics/_timeline_helpers.py:90` returns `path.stat().st_mtime * 1000`; `dfs/modules/forensics/timeline.py:555` uses it when a media record has no time.
- **Consequence:** a media record, location fix, Wi-Fi network or Bluetooth device with no time field is dated by the mtime of the JSON copy written into the case — acquisition or export time. It sorts as the newest observation on the timeline, and `TimelineEvent` carries no field saying the time was inferred, so no surface can distinguish it from an observed time. This is invented evidence in the time dimension.
- **Confidence:** high (four fallback sites, one helper, no provenance field). **Impact / Effort / Risk:** 4 / 2 / 2.
- **Proposed change:** either drop the fallback (an untimed record belongs in `undated_items`) or keep it and add `ts_source: "observed" | "filename" | "file_mtime"` to the event and its rendered rows.
- **Verify with:** a `wifi_history.json` with one record and no time; assert the event is either absent from the ledger or marked `file_mtime` — today it is unmarked.
- **Conductor track:** `a_timestamp_must_say_where_it_came_from` (bugfix)

#### F-3: Endpoint discovery invents host + path pairs nobody requested
- **Evidence:** `dfs/modules/network/api_discovery.py:38-39` — every `Host:` header is paired with every request line inside a nested loop and emitted as `kind="host+path"`.
- **Consequence:** a capture where A requested `/login` and B requested `/collect` also yields `A/collect` and `B/login`. The endpoint inventory, per-host clusters and the report's API surface all name endpoints no app contacted — the same invention class fixed for text-mined DNS in 2026-10-21, one module over.
- **Confidence:** high (the loop is unconditional). **Impact / Effort / Risk:** 4 / 2 / 2.
- **Proposed change:** pair a host with a path only when the same request line carried that host (parse request blocks), or drop the cross-product and keep `kind="path"` rows with no host.
- **Verify with:** `discover_api_endpoints_from_text("Host: a.example\nHost: b.example\nGET /x HTTP/1.1\nPOST /y HTTP/1.1")`; today it returns four pairs, two of them invented.
- **Conductor track:** `an_endpoint_must_be_one_that_was_requested` (bugfix)

#### F-4: The examiner's signing key is world-readable, and its `.asc` signature is not armored
- **Evidence:** `dfs/modules/reporting/chain_of_custody.py:176` writes an unencrypted PKCS8 key with `write_bytes`; `:205` writes raw RSA-PSS bytes; `:266-272` names the file `.asc` and returns `"armor": armor`.
- **Consequence:** under the usual umask the key that authenticates every report and certification is `0644` and unencrypted. The detached signature is binary while its name and its result flag say ASCII-armored, so a verifier that treats `.asc` as armored (gpg does) rejects a signature that is valid. `dfs/modules/forensics/snapshot.py:47-62` already creates its key with the correct mode.
- **Confidence:** high (mode from `write_bytes`; armour from the bytes actually written). **Impact / Effort / Risk:** 4 / 1 / 1.
- **Proposed change:** create the key with `os.open(..., 0o600)` like `snapshot.py`, and either base64-armour the PSS signature when `armor=True` or return `armor: False`.
- **Verify with:** `generate_examiner_keypair` under umask 022 and `stat` the file (`0o600`); sign with `armor=True` and assert the first byte is `-` (it is binary today).
- **Conductor track:** `the_signing_key_is_not_for_everyone` (bugfix)

#### F-5: `analyze evidence` throws away the parse-failure channel 1.4.1 added
- **Evidence:** `dfs_headless_cli/analyze.py:35` — `parse_directory_as_aleapp(input_dir)`, with no `failed_files` list, although the callee accepts one and the payload built below has no failure key.
- **Consequence:** a truncated `sms.json` beside a valid `contacts.json` produces a clean artifact list and exit 0. `dfs forensics parse` on the same directory prints `1 failed file(s)`. The product's central rule is unmet on the surface an operator is most likely to script, and a CI job that checks the exit status is told the directory was read completely.
- **Confidence:** high (call site and payload both visible). **Impact / Effort / Risk:** 4 / 1 / 1.
- **Proposed change:** pass the list, add `failed_files`/`truncated_scan` to the payload, and print the same sentence `forensics parse` prints.
- **Verify with:** the archived F-1 fixture; `dfs analyze evidence --dir <dir>` must name the failed file, as `dfs forensics parse --input-dir <dir>` already does.
- **Conductor track:** `analyze_must_name_a_failed_file` (bugfix)

#### F-6: TUI `report.generate` widens a corrupt payload to the whole case, and writes into a mistyped directory
- **Evidence:** `dfs_headless_cli/_tui_callback_report.py:194-198` — inline artifacts fall back to `summarize_case_manifest(report_case_dir)` and then to `{}`; a malformed `data_json` is an empty dict, not an error.
- **Consequence:** (a) a malformed payload plus a valid case silently produces a report over the case manifest instead of refusing the payload; (b) a mistyped `case_dir` writes an empty report into that directory before registration fails, creating a case-store file wherever the path pointed. The CLI refuses both, so the two surfaces disagree about the same arguments.
- **Confidence:** high for (a); high on the write path for (b). **Impact / Effort / Risk:** 4 / 2 / 2.
- **Proposed change:** distinguish "not supplied" from "could not decode" (`_json_from_param` returning an error, not `{}`), refuse a payload it cannot read, and validate `case_dir` before `case_output_path` creates anything.
- **Verify with:** dispatch `report.generate` with `data_json="{bad"` and a real case; assert the artefact count is refused, not replaced. Then dispatch with an empty temp dir as `case_dir` and assert no file was created.
- **Conductor track:** `a_report_payload_is_not_optional` (bugfix)

#### F-7: A wordlist line that cannot be decoded is published as "the PIN is not in this list"
- **Evidence:** `dfs-core/src/bruteforce.rs:107` — `let Ok(word) = line else { return false };` inside `find_any`, making the error arm at `:121` unreachable.
- **Consequence:** a wordlist with one invalid byte before the real password still returns `None`, and the caller reports "not found". A failed read and a completed search are the same answer; `dfs/modules/credentials/password.py:61` reads the same file with `errors="ignore"`, so the two paths disagree about the same bytes.
- **Confidence:** high (closure and unreachable arm both read). **Impact / Effort / Risk:** 3 / 2 / 1.
- **Proposed change:** propagate the decode error out of the iterator (yield `Err`) and return it as a named failure; make the Python path agree about encoding.
- **Verify with:** a wordlist `b"\xff\nsecret\n"` and the SHA-256 of `secret`; assert the call does not answer `None`.
- **Conductor track:** `a_failed_read_is_not_a_failed_match` (bugfix)

#### F-8: The wordlist sandbox fails open when its root cannot be resolved
- **Evidence:** `dfs-core/src/bruteforce.rs:42-47` — `if let (Ok(abs), Ok(root_abs)) = (p.canonicalize(), root.canonicalize())` is the entire containment check; either failure skips it and execution falls through to opening any regular file.
- **Consequence:** a `DFS_WORDLIST_ROOT` typo, an unmounted path or a permission error silently disables the confinement the variable exists to provide. That is the signature of a guard that cannot fail: the mistake looks like the secure case. `dfs/core/path_safety.py` treats an unresolvable root as an error.
- **Confidence:** high. **Impact / Effort / Risk:** 3 / 1 / 2.
- **Proposed change:** treat a set-but-unresolvable root as a refusal, and a root that does not contain the file as a refusal — the same shape as `path_safety`.
- **Verify with:** set `DFS_WORDLIST_ROOT` to a non-existent path and call `dictionary_attack` with a file outside it; today it succeeds.
- **Conductor track:** `a_sandbox_that_cannot_fail_is_not_one` (bugfix)

#### F-9: One malformed payload erases the whole correlation graph
- **Evidence:** `dfs-core/src/correlation.rs:75` — `serde_json::from_str(p).map_err(|e| PyValueError::new_err(e.to_string()))?` inside the payload loop.
- **Consequence:** `forensics correlate` with one truncated payload in ten returns no graph at all, discarding the nine that parsed. A partial failure is reported as a total one — the mirror image of the failure-as-absence rule fixed in 1.4.1, and the unit test pins the abort as intended.
- **Confidence:** high. **Impact / Effort / Risk:** 3 / 2 / 1.
- **Proposed change:** collect per-payload failures, return `failed_payloads` beside the surviving graph, and pin a test where one bad payload still yields the good edges.
- **Verify with:** two payloads, one truncated; assert the good payload's edges survive and the bad one is named.
- **Conductor track:** `one_bad_payload_must_not_erase_the_graph` (bugfix)

#### F-10: A dry run and a vulnerability check both claim access they never had
- **Evidence:** `dfs/modules/exploitation/bluetooth/exploits/__init__.py:130-139` — the `dry_run` branch returns `success=True, access_level=AccessLevel.SHELL, shell_access=True`; the live branch maps `result.vulnerable` (a detection) to `SHELL`.
- **Consequence:** a simulation reports a shell; a run that merely found the target unpatched also reports shell access. Any consumer that reads `access_level` without `metadata["dry_run"]` gets a compromise claim from lab mode.`dfs/modules/exploitation/usb/lock_bypass.py:127-138` and
  `dfs/modules/exploitation/wifi/wps.py:81-95` were both changed to the opposite rule with comments saying a simulation establishes no access, so the package now contradicts itself.
- **Confidence:** high. **Impact / Effort / Risk:** 4 / 1 / 1.
- **Proposed change:** `AccessLevel.NONE` on every simulated branch, and `success=False` (or a separate `vulnerable` field) for a live detection that achieved no access.
- **Verify with:** `pytest tests/modules/exploitation/test_bluetooth.py -q` with assertions on both branches.
- **Conductor track:** `a_simulation_establishes_no_access` (bugfix)

#### F-11: A rogue AP reports RUNNING with an invalid DHCP range and a discarded dnsmasq result
- **Evidence:** `dfs/modules/exploitation/wifi/rogue_ap.py:145` — `self._start_dnsmasq(config)` return value discarded; `:296` — `--dhcp-range=192.0.2.110,192.0.2.1100,12h`.
- **Consequence:** dnsmasq refuses the range, the AP hands out no lease, and the deployment reports `state=RUNNING, success=True`. A client that never associates and a handshake that never arrives are then attributed to the target rather than to this typo. `:268-271` already polls hostapd for exactly this failure; the sidecar gets no check.
- **Confidence:** high (literal and discarded return both read). **Impact / Effort / Risk:** 4 / 1 / 1.
- **Proposed change:** use `192.0.2.110`, check `_start_dnsmasq`'s result, and fail the deployment with a named error when DHCP cannot start.
- **Verify with:** a stubbed dnsmasq exiting non-zero; assert `success is False` and the error names dnsmasq.
- **Conductor track:** `a_rogue_ap_must_hand_out_a_lease` (bugfix)

#### F-12: An exhausted extraction schema is returned as an empty inbox
- **Evidence:** `dfs/modules/extraction/sms.py:63-64` — `if cur is None: return []`; the same shape in `_browser_extract_firefox.py`, `_browser_extract_chrome.py` and `messaging.py` for bookmarks, downloads, saved logins, Telegram and Signal.
- **Consequence:** a database whose schema the column ladder cannot read produces the same value as a genuinely empty table, so `dfs extract browser`/`sms` can report "no history / no saved logins / no messages" for a device whose databases were never read. `extract_chrome_history` and `extract_whatsapp` raise for the same condition, so the package contradicts itself within one file family.
- **Confidence:** high. **Impact / Effort / Risk:** 4 / 2 / 1.
- **Proposed change:** return the outcome the provider-query layer already models (`ok` / `empty` / `failed` + reason), and name the database and the schemas tried.
- **Verify with:** a non-SQLite `History` file; assert `dfs extract browser` names the file rather than reporting no history.
- **Conductor track:** `an_unread_schema_is_not_an_empty_inbox` (bugfix)

#### F-13: `getprop` cannot tell "no properties" from "could not parse", and every device field inherits the empty answer
- **Evidence:** `dfs/core/_adb_device_queries.py:37-43` — the regex drops every non-matching line and `{}` is returned; `:30` — `has_su` is `out.strip().endswith("0")`, false for a shell failure as well as for a device with no `su`.
- **Consequence:** a reformatted property block, an error banner returned with exit 0, or a partial read yields `model: Unknown`, `is_debuggable: False`, and a security audit that positively says "No su detected" and stays silent about ADB, developer options and unknown sources. An unreadable device is published as a clean, non-rooted one.
- **Confidence:** high for the swallow; medium on how often `getprop` misbehaves in practice. **Impact / Effort / Risk:** 3 / 2 / 1.
- **Proposed change:** return `(props, error)`; make `device info` say the property block was unreadable, and make the security audit list its unread checks.
- **Verify with:** stub `shell` to return `banner\n`; assert the record names an unreadable property block instead of `Unknown`.
- **Conductor track:** `an_unreadable_device_is_not_a_clean_one` (bugfix)

#### F-14: A manifest path containing `..` is verified and zipped as if it were inside the case
- **Evidence:** `dfs/core/_case_reporting.py:149` — a relative artifact path is joined with `case_dir / artifact.path` and nothing else; `:159-160` — `_stored_outside_case` returns `False` for any relative path, so the "outside the case" check cannot fire; the same join is used when the bundle zips the artifact.
- **Consequence:** a manifest holding `"path": "../../other-case/evidence.bin"` makes `case_evidence_inventory` hash another case's file and report it `verified` inside this case, and makes `export_case_bundle` put those bytes into the zip under this case's name. A bundle is supposed to be self-contained; the recipient cannot check the path. Registration refuses this path today, so the entry must come from an edited or legacy manifest — which is exactly the threat model the record's own docstrings describe.
- **Confidence:** high for the code path; medium for reachability (it requires an edited or legacy manifest). **Impact / Effort / Risk:** 3 / 1 / 1.
- **Proposed change:** resolve the joined path and refuse it when it is not inside the case, using `artifact_is_inside_case` — which exists, is documented as the rule both writers use, and is called by neither reader.
- **Verify with:** a manifest entry with a `..` path pointing at a file outside the case; assert `case_evidence_inventory` reports it `external` or `invalid` and `export_case_bundle` omits it.
- **Conductor track:** `a_bundle_must_not_carry_what_it_does_not_own` (bugfix)

#### F-15: The custody exhibit seals "Cryptographically Verified" over a file that is not there
- **Evidence:** `dfs/modules/reporting/chain_of_custody.py:305` — `_resolved_evidence` keeps `item.sha256` when the path does not exist, adds no status; `:137-146` — `verify_chain_of_custody` checks only `previous_hash` linkage; `dfs/templates/chain_of_custody.html:19-23` renders "Cryptographically Verified" from that status.
- **Consequence:** the exhibit lists a SHA-256 for bytes that are not present and no row says they are missing, under a seal that a reader will take as "the evidence was checked". The linkage is genuine; the inference it invites is not. An opposing examiner who asks to see the file finds nothing, and the document does not say why.
- **Confidence:** high (the resolve helper, the verifier and the template are all visible). **Impact / Effort / Risk:** 3 / 1 / 1.
- **Proposed change:** set `integrity_status: "missing"` when the path does not exist, render it, and word the seal as "ledger linkage verified" so it describes what was checked.
- **Verify with:** build the payload with a non-existent path and a recorded hash; assert `integrity_status == "missing"` and the rendered row says so.
- **Conductor track:** `a_seal_must_name_what_it_checked` (bugfix)

#### [upgraded]

#### F-16: The report shows five network analyses and calls the sum case-wide
- **Evidence:** `dfs/modules/reporting/context.py:419` (`_TRAFFIC_ANALYSIS_LIMIT = 5`), `:617` (`analyses = analyses[:_TRAFFIC_ANALYSIS_LIMIT]`), `:619-631` (`analysis_count`, `request_count`, `host_count`, `total_packets` computed after the slice); the APK section slices the same way.
- **Consequence:** a case with 20 capture analyses reports `analysis_count: 5` and sums five of them, in sentences that read as case-wide. Unlike `sqlite_analyzer`, there is no `truncated`/`hidden_count` beside the number, so a reader has no signal that a cap exists.
- **Confidence:** high. **Impact / Effort / Risk:** 3 / 1 / 1.
- **Proposed change:** compute the sums over the full set and the display list separately, or carry `analyses_truncated`/`analyses_hidden_count` and render `showing 5 of 20`. This is a sibling of the open `disclose_every_forensics_cap` track, whose criteria do not name this slice.
- **Verify with:** `build_report_context` over a case with six `network-analysis` artifacts; assert a total or a truncation flag exists — today neither does.
- **Conductor track:** `disclose_every_forensics_cap` (extend the open track)

#### [new feature]

#### F-17: A case cannot say which build produced it
- **Evidence:** `dfs/core/_case_models.py:8` — `CaseArtifact` carries `source_command` and no producer version; `dfs/core/_case_models.py:108` — `CaseManifest` carries `schema_version` only; `dfs/core/_case_reporting.py:102` publishes that schema version, and the engine version appears only at report time (`dfs/core/_case_reporting.py:994`, `dfs/modules/reporting/certification.py:143`).
- **Consequence:** a case acquired under 1.3 and reported under 1.5 labels every exhibit with 1.5. A parser change cannot be correlated with stored results, a bundle recipient cannot know which engine reproduces it, and no surface can answer "which build wrote this artifact". For a product whose output is meant to be reproducible, the producing build is part of the record.
- **Confidence:** high (no such field anywhere in `dfs/`). **Impact / Effort / Risk:** 3 / 2 / 1.
- **Proposed change:** record `engine_version` (and the Rust extension's version) in the manifest at creation, and per artifact at registration; render it in the integrity report and the certification.
- **Verify with:** register an artifact, then assert `case_manifest.json` names the build that wrote it — today the key does not exist.
- **Conductor track:** `a_case_must_name_the_build_that_wrote_it` (feature)

#### [UI/GUI/UX/GUX]

#### F-18: A project switch sets the active case without applying it
- **Evidence:** `kokertechdfs/ui/main_window.py:1272` (`self._active_case = created_case`) and `:1276` (`self._active_case = None`) inside `switch_project`; `:1325` — `_apply_active_case` is the only function that calls `_status_bar.update_case`, `_refresh_case_record`, `_view_manifest_action.setEnabled` and `_context.set_case`.
- **Consequence:** after "New Project", the status bar, the record verdict, View Manifest and `AppContext` all still name the previous case, while quick actions and newly opened module windows use the new one. A neutral switch leaves the shell presenting a case the operator just detached; opening the case browser (which goes through `set_active_case`) exposes the difference.
- **Confidence:** high (both assignments and the single apply path read). **Impact / Effort / Risk:** 3 / 1 / 1.
- **Proposed change:** call `_apply_active_case` from `switch_project` for both branches, as the browser path already does.
- **Verify with:** `pytest tests/gui -k case_switch` plus an assertion that the status bar names the new case after a neutral switch.
- **Conductor track:** `a_case_switch_must_reach_every_surface` (bugfix)

#### F-19: A report exported from the GUI lands where the bundle does not look
- **Evidence:** `kokertechdfs/exports.py:53-58` returns `<case>/exports`; no `register_case_artifact` exists anywhere in `kokertechdfs/` except case creation (`kokertechdfs/ui/main_window.py:129`) and triage (`kokertechdfs/ui/triage_wizard.py:480`); `dfs/core/_case_reporting.py:765` ships `case_manifest.json`, `logs/` and `reports/` plus registered artifacts.
- **Consequence:** "Export HTML" writes `case/exports/…html`, which is neither registered nor inside any path the bundle copies. The same report produced by the CLI is registered and lands in `reports/`, so it ships. Two paths in one product produce one artifact with two different fates, and the examiner who used the GUI hands over a bundle without their own report.
- **Confidence:** high (directory, registration absence and bundle include-list all read). **Impact / Effort / Risk:** 3 / 1 / 1 (the fix is parity with the CLI, not new machinery).
- **Proposed change:** make the GUI write to `<case>/reports` and register it through the same helper the CLI uses; see §8.2 for why the fix is parity, not "register every derivative".
- **Verify with:** export a report from the GUI into a case, then list the zip's names and `case_manifest.json`; today neither contains it.
- **Conductor track:** `a_gui_export_belongs_to_the_case` (bugfix)

#### F-20: An exploitation result is exported as a chain-of-custody document
- **Evidence:** `kokertechdfs/exports.py:146` — `is_chain_report = "chain_summary" in result or "evidence_count" in result`; every exploitation result carries `evidence_count`.
- **Consequence:** exporting any exploit result takes the chain-of-custody template, which fills `entry_count` from an evidence count and lists no entries. The exhibit is titled as a custody record, claims N entries, contains none, and reports `verification: unknown` — an assertion of custody over nothing. The heuristic also captures any future result carrying that key.
- **Confidence:** high. **Impact / Effort / Risk:** 3 / 1 / 1.
- **Proposed change:** select the template on `chain_summary` (or an explicit result kind), not on a field any result may carry.
- **Verify with:** export `{"evidence_count": 2, "success": true}` as HTML; assert it does not render the custody title.
- **Conductor track:** `a_custody_exhibit_needs_custody_entries` (bugfix)

#### F-21: Closing a window mid-export still blocks the loop, twice
- **Evidence:** `kokertechdfs/ui/module_window.py:772` and `:804` call `wait_for_export()`; `kokertechdfs/ui/export_orchestrator.py:266` implements it as a plain `worker.wait(timeout_ms)` with a 5 s default and no pump.
- **Consequence:** closing during a bundle export freezes the shell for up to 5 s, then up to 5 s again — beside a lane wait that was just rewritten to pump in 25 ms slices for exactly this reason. Cancel is cooperative between artifacts, so one large artifact holds the freeze. The two guard tests (`test_close_does_not_block_the_event_loop.py`, `test_export_runs_off_the_gui_thread.py`) each pass on their own side of the seam.
- **Confidence:** high (`wait()` with no `processEvents` is unambiguous). **Impact / Effort / Risk:** 3 / 1 / 2.
- **Proposed change:** give the export join the same pumped wait the lanes use, and one test that closes *while* an export is in progress.
- **Verify with:** a GUI test with an export worker sleeping 3 s; assert the loop ticks during `closeEvent`.
- **Conductor track:** `stop_blocking_the_event_loop_on_close_and_export` (residual of the landed track — its phases for the lane wait do not cover the export join)

#### F-22: Quick-action results are matched by action id, and one idle lane stops the shared drain
- **Evidence:** `kokertechdfs/ui/main_window.py:1009` keys runs by `action_id`; `:1024` — `run_key = runs.pop(0) if runs else None`; `kokertechdfs/workers.py:313-315` emits `busyChanged(False)` once per lane that became idle; `kokertechdfs/ui/main_window.py:1043` stops the only poll timer on that signal.
- **Consequence:** with two devices, the first result takes the oldest run key, so the wrong job row completes and the other stays "running". The first lane to idle stops the timer that drains results, so the second result can sit undelivered until an unrelated action restarts the poll and then matches it to the wrong run.
- **Confidence:** high (key derivation, unconditional pop and per-lane emit all read). **Impact / Effort / Risk:** 3 / 2 / 1.
- **Proposed change:** carry the `run_key`/target through the result signal, and stop the poll only when every lane is idle.
- **Verify with:** two serials, two screenshot runs; assert both job rows finish and each names its own serial.
- **Conductor track:** `a_result_must_know_which_device_it_came_from` (bugfix)

#### F-23: The case browser scans every manifest on the UI thread and hides the ones it cannot parse
- **Evidence:** `kokertechdfs/ui/case_browser.py:286` — `json.loads(manifest_path.read_text(...))` per case inside the dialog's scan; a decode or I/O error takes `continue` with no count.
- **Consequence:** opening the picker freezes the shell while it reads every case, and the case whose manifest was truncated by an interrupted write — the one most in need of attention — is silently omitted, so it reads as "that case is not here". The rule the engine adopted for parse failures is not applied to the picker.
- **Confidence:** high. **Impact / Effort / Risk:** 2 / 2 / 1.
- **Proposed change:** scan off the UI thread, and show "N cases could not be read" with the paths.
- **Verify with:** a case root with 30 manifests and one truncated; assert the dialog names the unreadable one.
- **Conductor track:** `a_case_browser_must_not_hide_a_case` (bugfix)

#### F-24: A persistent error is erased by the next status message
- **Evidence:** `kokertechdfs/ui/status_bar.py:197` (`set_message`) and `:205` (`set_error`) write the same `_msg_label` and stop the same timer; `set_message` always applies the accent style, so it also clears the error colour.
- **Consequence:** the 2026-10-31 fix made a failure durable (`duration_ms=0`) but left one slot for two messages, so any later announcement — a project opened, a device selected — replaces the failure with green text. The examiner who looks back at the screen sees a message where the error was.
- **Confidence:** high for the mechanism; medium on how often a message follows a failure before it is read. **Impact / Effort / Risk:** 3 / 1 / 1.
- **Proposed change:** give errors their own label (or a precedence rule: a sticky error is only replaceable by another error or an explicit dismiss).
- **Verify with:** set an error, then set a message; assert the error is still visible or its dismissal was explicit.
- **Conductor track:** `an_error_must_survive_the_next_message` (bugfix)

#### F-25: A failed engine load in the frozen build renders as an empty catalog
- **Evidence:** `kokertechdfs/launcher.py:177-183` catches every exception, logs, and sets `catalog = {"modules": []}`; `:230` applies it and never sets a callback.
- **Consequence:** a broken install, a missing native extension or an unreadable config presents as a grid with no modules, no dialog and no message. Every action then answers "Engine callback unavailable", which an operator reads as a broken action rather than a broken install. In the windowed frozen build there may be no console to carry the traceback.
- **Confidence:** high for the swallow and the empty catalog; medium for what a given frozen build can write to disk. **Impact / Effort / Risk:** 3 / 1 / 1.
- **Proposed change:** show a named failure in the window (and a startup log path), instead of an empty grid; keep the engine's own logging alive as `bridge.py` does.
- **Verify with:** `kokertechdfs.launcher.main` with `make_app_context` raising; assert the window names the failure.
- **Conductor track:** `an_empty_grid_is_not_a_diagnosis` (bugfix)

---

## 7. Pass B — persona critiques

Personas run for this scan: **the DFIR examiner**, **the adversary**, **the release
engineer**, **the bench operator**, **the maintainer**. Each wrote without seeing the
others; each had to name one Pass A finding it believes is wrong or over-rated. The
disagreements are the point, and three of them converged on the same correction (§8.2).

#### Persona: the DFIR examiner — admissibility and completeness

**Unique finding** (raised by no other pass):
- **Evidence:** `dfs/templates/chain_of_custody.html:19-23` seals the exhibit "Cryptographically Verified" from `verification.status`, while `dfs/modules/reporting/chain_of_custody.py:305` leaves a vanished file's recorded SHA-256 in place with no status.
- **Consequence:** the seal describes ledger linkage but invites "the evidence was checked"; a cross-examining expert asks to see the file and the document does not say it is gone.
- **Impact / Effort / Risk:** 3 / 1 / 1.

**Disagreements with Pass A:**
| Pass A finding | This persona's position | Reasoning |
|---|---|---|
| F-19 | Over-rated as written | Registering GUI-generated reports would put derivatives into the evidence inventory and change the bundle digest on every re-export; what the examiner needs is to be told the file is outside the record, and for it to ship. 2/1/1. |

**What this lens explicitly cannot judge:** Rust panic semantics, GUI threading
reachability at a bench, and legal sufficiency in any specific jurisdiction. It also
confirmed three things it expected to be broken are sound: the certification's canonical
digest, the chain head inside the signed body, and the record window labelled
`source: "case record"`.

#### Persona: the adversary — make the tool assert something false

**Unique finding** (raised by no other pass):
- **Evidence:** `dfs/core/_case_reporting.py:149` joins a relative artifact path with the case dir and nothing else; `:159-160` returns `False` from `_stored_outside_case` for every relative path.
- **Consequence:** a `..` path in a manifest is hashed as `verified` inside this case and zipped into its bundle — another case's bytes, under this case's name.
- **Impact / Effort / Risk:** 3 / 1 / 1.

**Disagreements with Pass A:**
| Pass A finding | This persona's position | Reasoning |
|---|---|---|
| F-19 | The observation is right, the remedy is wrong | Registering exports makes the inventory a mix of evidence and products of evidence. Move the default to `reports/` — which the bundle already ships — and say the file is not registered. |
| F-14 | Needs an explicit classification | It is a containment defect (`improved`), not a `[new feature]`: `artifact_is_inside_case` already exists and is used by neither reader. |

**What this lens explicitly cannot judge:** no GUI, no real adb/airodump tooling, no
fuzzing this pass. It considered the DEX header checks as a second candidate and did not
confirm that a consumer treats those values as verified, so it left them out of the top.

#### Persona: the release engineer — ship it and answer the bug report

**Unique finding** (raised by no other pass):
- **Evidence:** `kokertechdfs/launcher.py:181-183` swallows the engine-load failure into an empty catalog; the windowed spec sets `console=False`, so there is no console to carry it.
- **Consequence:** three distinct packaging failures (missing extension, bad config, unreadable engine) present identically as "the app opens empty", with no artifact a maintainer can ask the reporter for.
- **Impact / Effort / Risk:** 3 / 1 / 1.

**Disagreements with Pass A:**
| Pass A finding | This persona's position | Reasoning |
|---|---|---|
| F-1 | Over-rated at impact 4 | `.tsv` is the documented ALEAPP import path; a user with a genuine ALEAPP export depends on it. The defect is detection breadth, not TSV support — fix by requiring a positive marker, and keep impact at 3. |

**What this lens explicitly cannot judge:** it had no terminal, so the frozen-artifact
claims are read from the spec and launch path rather than observed; it cannot weigh NTFS
ACLs against the POSIX-mode reasoning in F-4, and cannot judge forensic correctness of
any parser.

#### Persona: the bench operator — use it at 3 a.m.

**Unique finding** (raised by no other pass):
- **Evidence:** `kokertechdfs/ui/status_bar.py:197-203` — `set_message` overwrites the label and stops the timer that `set_error` set, and applies the accent colour.
- **Consequence:** a durable failure is erased by the next ordinary announcement; the screen shows a green message where the error was.
- **Impact / Effort / Risk:** 3 / 1 / 1.

**Disagreements with Pass A:**
| Pass A finding | This persona's position | Reasoning |
|---|---|---|
| F-19 | Right symptom, wrong mechanism | The bundle already ships `reports/` while the GUI writes to `exports/`; the fix is the directory, not registering every export. 3/1/1. |

**What this lens explicitly cannot judge:** whether the pumped close path really
repaints, the thread safety of every `set_message` call site, and Rust TUI wrapping on a
narrow terminal.

#### Persona: the maintainer — inherit it in six months

**Unique finding** (raised by no other pass):
- **Evidence:** `tests/gui/test_close_does_not_block_the_event_loop.py` and the export
  off-thread test each pass, while `kokertechdfs/ui/module_window.py:772` joins the
  export thread unpumped. The rule "closing never blocks" is enforced only by a docstring
  across the seam between the two guards.
- **Consequence:** the next person to touch either path sees a green suite and no test
  that would fail, so the rule quietly stops being true.
- **Impact / Effort / Risk:** 3 / 1 / 2.

**Disagreements with Pass A:**
| Pass A finding | This persona's position | Reasoning |
|---|---|---|
| F-4 | Two fixes welded into one record | The key mode and the armour flag are independent one-line changes with different blast radii; fused, the cheap half ships as "the whole fix" and the `.asc` mismatch survives. Split them. |

**What this lens explicitly cannot judge:** admissibility, Rust/CLI behaviour, and
whether the `.tsv` short-circuit is deliberate.

---

## 8. Pass C — synthesis (the critique of the critique)

### 8.1 Deduplication

- Two personas (adversary, maintainer) and one worker independently described F-21
  (the unpumped export join). The maintainer's "the guards never intersect" is the same
  defect seen from the test layer; it is merged into F-21, and its test recommendation
  kept.
- Three worker reports named the same failure-as-absence shape in five files
  (`sms.py`, the two browser extractors, `messaging.py`). Merged into F-12; the
  per-file list lives in `_xray_scan/micro-dfs-modules-exploitation.md`.
- The `analyze evidence` finding appeared in two workers. Kept once (F-5).
- The examiner's seal finding and the custody `_resolved_evidence` note from the
  forensics pass are one defect: the exhibit asserts a hash it cannot currently check.
  Merged into F-15.
- Carried defects already covered by open tracks were removed from Pass A after
  verification: `undated_item_count`'s 20-row cap (`disclose_every_forensics_cap`
  criterion 3 — still unimplemented, still claimed in `docs/USER_MANUAL.md:534`),
  runtime-log paging, the event-chain claim, the TUI capped counts, and the report's
  100-row inventory. They appear in §8.5, not as new work.

### 8.2 Contradictions and resolutions

| Contradiction | Position A | Position B | Resolution and why |
|---|---|---|---|
| How to fix the GUI export that never ships (F-19) | Register every export as an artifact (this report's first draft) | Move the default to `<case>/reports` and stop there (three personas) | **Do both, because the CLI already does both.** `dfs report generate` writes inside `reports/` *and* registers the output; `export_case_bundle` ships `reports/` wholesale plus registered artifacts. The defect is that two surfaces producing the same artifact disagree, so parity is the standard, not a new policy. The "dilutes the inventory" objection is answered by what registration already carries: `parent_artifact_ids` and `metadata` make a derived report distinguishable from acquired evidence. |
| Whether F-1's impact is 4 | The SMS and contacts families vanish with no failure record (impact 4) | Over-rated, because `.tsv` is the documented ALEAPP path (impact 3) | **Impact stays 4; the fix changes.** The loss is two evidence families and the absence of a failure line, not the TSV import. The remedy is positive detection (a LAVA marker, or a TSV header matching a known ALEAPP family), never dropping TSV support. |
| Whether F-14 is `improved` or `[new feature]` | A containment defect in existing checks | A new capability (bundle integrity) | **`improved`.** `artifact_is_inside_case` exists, is documented as the rule, and is called by neither reader. New machinery would be the wrong answer to a missing call. |
| One record or two for F-4 | One finding: the signing key is unsafe | Two: mode, then armour | **Split at implementation, keep one record.** The mode change is a three-line fix with no format impact; the armour change alters an output format and needs its own test and migration note. They share an evidence line but not a release note. |
| Whether to record refusals / simulations as case events | More events make the record more complete | A simulation is not evidence about the device | **Already resolved and unchanged:** refusals live in the authorisation trail (2026-10-31 decision), and F-10's fix removes the access claim rather than annotating it. Do not add a `simulated` flag to `ExploitResult.access_level`; report the observed outcome. |

### 8.3 Blind spots — what every pass missed

Checking the mechanical surfaces against the findings:

- **The 200-file test-gap list is unaccounted for by any finding.** No pass examined
  whether the files it names are genuinely uncovered (a a fixture-based test is invisible
  to the heuristic). That is a sweep, not a finding, and it belongs in a dedicated pass.
- **`scripts/Dfs.psm1` (619 lines) received no semantic review from any pass**, yet it
  is a user-facing surface that shells out to the CLI. Its argument quoting was fixed
  in `b4e501c`; nothing checked whether that fix has siblings.
- **The PowerShell / TUI / GUI catalogs are generated from one source, but no pass
  checked the generated files against the *behaviour* they describe.** The `--check`
  guards prove the catalog matches its generator, not that either matches the registry.
- **Marker debt inside `conductor/` is project history, not code debt.** The sweep counts
  previous scan reports as marker sites; a reader who takes "37 WARNING" at face value
  will hunt markers that are quotations. No pass corrected the denominator in the report
  body — this section does.
- **`uv.lock` and both `Cargo.lock` files were classified Tier 3 and never read**; a
  supply-chain review (yanked crates, duplicate versions, license) is absent from this
  scan and from every prior one.
- **No finding covers the fact that the scan itself writes `_xray_scan/` into the tree.**
  It is gitignored, so the working tree stays clean; worth stating because a reader
  re-running the sweep will otherwise be surprised by it.

### 8.4 Ranked best options

Ranked by impact ÷ (effort × risk), then by confidence. A ratio is a cost-effectiveness
measure, not an importance ranking — which is why the top of this table is not the same
order as §1.

| Rank | Option | Tag | Impact | Effort | Risk | Confidence | Ratio | Depends on |
|---|---|---|---|---|---|---|---|---|
| 1 | Pass the failure list `analyze evidence` already receives (F-5) | improved | 4 | 1 | 1 | high | 4.00 | — |
| 2 | Create the signing key `0600` (F-4a) | improved | 4 | 1 | 1 | high | 4.00 | — |
| 3 | Report `AccessLevel.NONE` from a simulation and from a detection (F-10) | improved | 4 | 1 | 1 | high | 4.00 | — |
| 4 | Fix the DHCP literal and check dnsmasq (F-11) | improved | 4 | 1 | 1 | high | 4.00 | — |
| 5 | Refuse a manifest path that escapes the case (F-14) | improved | 3 | 1 | 1 | high | 3.00 | — |
| 6 | Mark a missing custody file instead of sealing over it (F-15) | improved | 3 | 1 | 1 | high | 3.00 | — |
| 7 | Make the project switch apply the case it sets (F-18) | UI | 3 | 1 | 1 | high | 3.00 | — |
| 8 | Select the custody template on `chain_summary` only (F-20) | UI | 3 | 1 | 1 | high | 3.00 | — |
| 9 | Give the export join the pumped wait the lanes use (F-21) | UI | 3 | 1 | 2 | high | 1.50 | the open close-blocking track |
| 10 | Fail the wordlist sandbox closed (F-8) | improved | 3 | 1 | 2 | high | 1.50 | — |
| 11 | Move the GUI export to `reports/` and register it (F-19) | UI | 3 | 1 | 1 | high | 3.00 | the resolution in §8.2 |
| 12 | Detect ALEAPP positively (F-1) | improved | 4 | 2 | 2 | high | 1.00 | — |
| 13 | Stop inventing timeline timestamps, or name the source (F-2) | improved | 4 | 2 | 2 | high | 1.00 | — |
| 14 | Pair hosts with the paths they actually requested (F-3) | improved | 4 | 2 | 2 | high | 1.00 | — |
| 15 | Give extraction a failed-schema channel (F-12) | improved | 4 | 2 | 1 | high | 2.00 | — |
| 16 | Return `(props, error)` from `getprop` (F-13) | improved | 3 | 2 | 1 | high | 1.50 | — |
| 17 | Propagate the wordlist decode error (F-7) | improved | 3 | 2 | 1 | high | 1.50 | — |
| 18 | Carry `run_key`/serial through the result signal (F-22) | UI | 3 | 2 | 1 | high | 1.50 | — |
| 19 | Make `report.generate` refuse a payload it cannot read (F-6) | improved | 4 | 2 | 2 | high | 1.00 | — |
| 20 | Keep a failed payload out of the correlation abort (F-9) | improved | 3 | 2 | 1 | high | 1.50 | — |
| 21 | Give errors their own status-bar slot (F-24) | UI | 3 | 1 | 1 | high | 3.00 | — |
| 22 | Disclose the five-analysis slice (F-16) | upgraded | 3 | 1 | 1 | high | 3.00 | the open cap track |
| 23 | Scan off-thread and name unreadable cases (F-23) | UI | 2 | 2 | 1 | high | 1.00 | — |
| 24 | Record the producing build in the case (F-17) | new feature | 3 | 2 | 1 | high | 1.50 | a manifest schema bump |
| 25 | Show a named engine-load failure (F-25) | improved | 3 | 1 | 1 | high | 3.00 | a startup log sink |

**The one thing to fix first** is rank 1: `analyze evidence` is the only place where a
value the engine now computes correctly is dropped by the caller, on the surface most
likely to be scripted, and the fix is one argument.

### 8.5 Rejected options, and why

- **Re-proposing the 2026-10-31 tracks.** Five of those eight landed this week
  (`7a7756f`, `7e811ff`, `83b8bc9`, `e0be6c2`, `60d9fc1`) and only manual checkpoints
  remain unticked; they are not re-described. Two are genuinely open —
  `disclose_every_forensics_cap` (19/19 phases) and
  `narrow_the_event_chain_claim_and_anchor_it_outside_the_case` (13/13) — and are
  carried in this report only where the code today still contradicts them: F-16
  extends the cap track, and the undated-count claim is named in §4.1 rather than
  re-proposed. F-21 is a residual of the landed close/export track, not a new idea.
- **Registering the exported bundle zip as an artifact.** `CHANGELOG.md:337-345` records
  this as an open product decision, not a defect; re-proposing it would be noise.
- **Raising any cap** (5 analyses, 20 texts, 4× tables, 100 inventory rows). The bound is
  defensible; the defect is that the reader is not told it was hit.
- **Dropping `.tsv` ALEAPP support.** Rejected by the release persona's argument: it is
  the documented import path. Positive detection fixes the defect without removing a feature.
- **A `simulated: true` flag on exploit results.** Rejected: a flag nobody reads is how
  F-10 got here. Remove the access claim; let a caller opt into simulation explicitly.
- **Adding an in-case anchor for `chain_head_sha256`.** Rejected in 2026-10-31 and still
  correct: an anchor behind the same permissions publishes a stronger claim with no more
  evidence. The open track owns the decision about what leaves the case.
- **A whole-tree CRLF/whitespace normalisation.** 129 CRLF-only files are mostly docs;
  a whole-tree reformat would bury every real change in the next review.
- **Treating the 200-file test-gap signal as a work item.** It is a heuristic that cannot
  see fixtures, subprocesses or public-API imports; it is named as a blind spot in §8.3
  instead of being turned into 200 findings.

---

## 9. Conductor handoff

**Status:** conductor is installed (`conductor/product.md`, `conductor/tech-stack.md`,
`conductor/tracks.md`, `conductor/workflow.md`). **No track was scaffolded by this scan** —
creating one is a change to the project's registry, so it waits for the user's choice.

**Scaffolded on request, 2026-11-05:** the top three options that were still open —
F-4, F-10 and F-11 (ranks 2 to 4) — now exist as
`the_signing_key_is_not_for_everyone_20261105`,
`a_simulation_establishes_no_access_20261105` and
`a_rogue_ap_must_hand_out_a_lease_20261105`, each with `spec.md`, `plan.md` and
`metadata.json`, and are registered under "2026-11-05 scan" in `conductor/tracks.md`.
Rank 1 (F-5) was fixed before the scaffold (`09f97d0`), so it has no track; the other
eleven rows of the table below remain proposals.

Proposed set, in the structure the registry uses (one directory per finding, with
`spec.md`, `plan.md`, `metadata.json`):

| Proposed track | Covers | Type | Severity | Phase sketch |
|---|---|---|---|---|
| `analyze_must_name_a_failed_file` | F-5 | bugfix | high | Red test on the archived F-1 fixture → pass `failed_files` → payload + sentence + exit-status decision |
| `the_signing_key_is_not_for_everyone` | F-4 | bugfix | high | Red test on mode → `os.open(…, 0o600)` → armour or `armor: False` in a second commit |
| `a_simulation_establishes_no_access` | F-10 | bugfix | high | Red test per branch (dry run, detection) → `AccessLevel.NONE` → check every vector wrapper for the same mapping |
| `a_rogue_ap_must_hand_out_a_lease` | F-11 | bugfix | high | Red test with a failing dnsmasq → fix the range → propagate the result → `RUNNING` only on success |
| `a_bundle_must_not_carry_what_it_does_not_own` | F-14 | bugfix | high | Red test with a `..` manifest entry → containment check in inventory and bundle → legacy-case behaviour stated |
| `a_seal_must_name_what_it_checked` | F-15 | bugfix | medium | Red test with a missing file → `integrity_status` → template wording |
| `a_gui_export_belongs_to_the_case` | F-19, F-20 | bugfix | medium | Red GUI test on the zip contents → `reports/` + registration parity → template selection by `chain_summary` |
| `a_case_switch_must_reach_every_surface` | F-18 | bugfix | medium | Red GUI test on the status bar after a neutral switch → call `_apply_active_case` |
| `detect_aleapp_positively` | F-1 | bugfix | high | Red test with `sms.json` + a stray TSV → positive marker → `summary` names the skipped registry |
| `a_timestamp_must_say_where_it_came_from` | F-2 | bugfix | high | Red test with an untimed record → either drop the fallback or add `ts_source` → render it in CLI/TUI/report |
| `an_endpoint_must_be_one_that_was_requested` | F-3 | bugfix | high | Red test on the two-host fixture → pair within a request block → cluster counts |
| `an_unread_schema_is_not_an_empty_inbox` | F-12, F-13 | bugfix | high | Red test per extractor → `(records, error)` → audit inherits the failure channel |
| `the_tui_must_not_widen_a_payload` | F-6 | bugfix | high | Red test with malformed `data_json` and with a mistyped `case_dir` → refuse before writing |
| `an_error_must_survive_the_next_message` | F-24 | UI | medium | Red test: error then message → separate slot or precedence rule |
| `a_case_must_name_the_build_that_wrote_it` | F-17 | feature | medium | Manifest schema decision → record at creation and registration → render in integrity + certification |

Extend, do not duplicate: `disclose_every_forensics_cap` (F-16) is one of the two
still-open 2026-10-31 tracks. `stop_blocking_the_event_loop_on_close_and_export`
(F-21) has landed, but its phases never covered the export join, so F-21 belongs in a
follow-up phase rather than a new track. The five landed plans also still carry 1–3
unchecked manual-verification steps each — somebody has to sit in front of this product
for those, and this scan cannot.

---

## 10. Verification appendix

| Claim in this report | How to reproduce |
|---|---|
| Coverage numbers, tiers, character profile | `./.venv/Scripts/python.exe .agents/skills/project-xray-deep-scan-triscale-audit/scripts/xray_sweep.py --root . --out _xray_scan` |
| Every citation resolves and the report has all required sections and tags | `./.venv/Scripts/python.exe .agents/skills/project-xray-deep-scan-triscale-audit/scripts/check_report_citations.py --report SCAN_REPORT_Dfs_20261105.md --root .` |
| The three source-side credential hits are not secrets | read `dfs/modules/apk/_code_signals.py:104`, `dfs/modules/exploitation/bluetooth/gatt.py:95`, `tests/fixtures/sqlite_wal.py:22` (values deliberately not reproduced here) |
| F-1's short-circuit | `dfs/modules/forensics/artifacts.py:71` plus `dfs/modules/forensics/aleapp_compat.py:21` |
| F-2's fallback | `dfs/modules/forensics/timeline.py:219` → `dfs/modules/forensics/_timeline_helpers.py:90` → `dfs/modules/forensics/timeline.py:555` |
| F-4's mode and bytes | `dfs/modules/reporting/chain_of_custody.py:176`, `:205`, `:266` |
| F-14's escape | `dfs/core/_case_reporting.py:149`, `:159` |
| F-21's unpumped join | `kokertechdfs/ui/module_window.py:772`, `kokertechdfs/ui/export_orchestrator.py:266` |
| F-22's run-key match and timer stop | `kokertechdfs/ui/main_window.py:1009`, `:1024`, `:1043`; `kokertechdfs/workers.py:313` |
| Full per-area detail and what each pass did not read | `_xray_scan/micro-dfs-core.md`, `micro-dfs-modules-forensics.md`, `micro-dfs-modules-exploitation.md`, `micro-kokertechdfs.md`, `micro-dfs-headless-cli.md`, `micro-rust.md` |
| Pass B's raw, independent sections | `_xray_scan/persona-examiner.md`, `persona-adversary.md`, `persona-release.md`, `persona-operator.md`, `persona-maintainer.md` |

**Scan limits and honest caveats:**

- **Nothing was executed.** No `pytest`, no `cargo test`, no device, no capture, no GUI
  drive. Every finding is a reading of code at `60d9fc1`; the `verify with` lines are
  proposals, not results. A finding that is wrong about reachability (F-14 is the likely
  candidate: it needs an edited or legacy manifest) costs a reader one test, not a data loss.
- **The semantic pass covered ~150 of 777 Tier-1 files** in full or in the cited windows,
  through six area passes. The other ~1,080 files were profiled mechanically only. §2
  names the areas that got no semantic treatment at all.
- **The test suite was not audited.** Two guard tests were read because a finding
  contradicted them; the rest of `tests/` is a separate job.
- **The `conductor/archive/` claims were not re-audited.** Two archived or open claims
  were checked because this scan contradicts them; 60 archived plans were not.
- **No runtime or environmental behaviour was observed:** timing, thread scheduling,
  real adb/airodump/dnsmasq output, Windows file permissions in a frozen build, and any
  behaviour that depends on a live device are all unverified.
- **Terminal access was intermittent during the scan** (the shell tool refused twice);
  the commands in this appendix were run during the windows when it was available, and
  the rest of the evidence came from direct file reads.
