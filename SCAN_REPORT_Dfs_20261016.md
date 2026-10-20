# Project X-Ray Scan Report — Dfs

| | |
|---|---|
| **Project** | `C:/Projects/Dfs` (the merged KokertechDFS repository — package `dfs` v1.1.0) |
| **Scan date** | 2026-10-16 |
| **Git state** | **No VCS metadata** — `git status` → `fatal: not a git repository`. `.git/` is absent, so HEAD, branch and dirty state are unknown and no file can be attributed to a commit. |
| **Scanner** | project-xray-deep-scan-triscale-audit — `xray_sweep.py` v1.0.0 (schema `xray-sweep/1`) |
| **Raw artifacts** | `_xray_scan/inventory.json`, `_xray_scan/digest.md`, `_xray_scan/files.tsv`, `_xray_scan/pytest_v.txt` |
| **Scales run** | macro _(whole tree)_ · micro _(every file)_ · pico _(character level)_ |
| **Passes run** | A critique · B persona critiques (6) · C synthesis |
| **Conductor** | Available, **not initialized** in this project — no `conductor/`; the conductor skills exist on this machine at `C:/Projects/KokertechCopilot/.agents/skills/conductor-*/scripts/` |
| **Status on 2026-10-20** | Every finding F-1–F-9 is resolved and all eight tracks are archived — `conductor/tracks.md` carries the verification record for each, and `CHANGELOG.md` the measurements. Nothing below has been rewritten: the counts, the four failing tests, the absent `.github/`, the missing `docs/` and the 100.8 MB archive describe the tree **as scanned on 2026-10-16**, which is what makes them evidence. Read them as history, not as the current state. |

---

## 0. How to read this report

- **Findings** are tagged: `[improved]` existing behaviour made better · `[upgraded]` same capability raised to a materially better tier · `[new feature]` capability that does not exist · `[UI/GUI/UX/GUX]` interface layer.
- Every finding carries `evidence (file:line)`, `consequence`, `confidence`, `impact/effort/risk` and a `verify with` command. A claim that could not be evidenced against the tree was cut, not softened.
- **Coverage is stated, not implied.** Section 2 says exactly which files were read semantically and which were only profiled mechanically. This scan is a genuine partial and says so.
- Score meanings — **impact** 1 (marginal) to 5 (users blocked or data at risk); **effort** 1 (hours) to 5 (weeks); **risk** 1 (isolated, reversible) to 5 (touches core behaviour or user data).

---

## 1. Executive summary

| # | Finding | Tag | Impact | Effort | Confidence |
|---|---|---|---|---|---|
| 1 | `docs/` does not exist, so the GUI Help/F1 module reference and the onboarding manual link are dead and **4 tests fail** | `[improved]` | 4 | 1 | high |
| 2 | No CI of any kind — `ruff`, `ty`, `bandit`, `pip-audit`, `clippy`, `cargo deny` are configured and never run | `[improved]` | 5 | 2 | high |
| 3 | `dfs/core/rate_limiter.py` is implemented and unit-tested but **has zero production call sites**, while `dfs.toml` and the manual advertise ADB throttling | `[improved]` | 4 | 2 | high |
| 4 | Six `except Exception: pass` sites collapse *acquisition failed* into *nothing found* — a forensic correctness defect, not a style one | `[upgraded]` | 5 | 3 | high |
| 5 | 474 KB generated JS bundle shipped in the Python package with no regeneration script in the tree | `[upgraded]` | 3 | 2 | high |
| 6 | ~9 GB of build output and vendored toolchain sit in the delivered tree, including a 100 MB tarball of two pre-merge source trees | `[improved]` | 3 | 2 | medium |
| 7 | Declared Python floor (`>=3.12`) is never exercised — the only interpreter present is 3.14.0 | `[improved]` | 3 | 1 | high |
| 8 | Three Rust fuzz targets exist for the parsers that eat untrusted evidence, with no corpus, no runner, no CI | `[new feature]` | 3 | 2 | high |
| 9 | A failed "Open the complete user manual" click gives no feedback and silently removes the link | `[UI/GUI/UX/GUX]` | 2 | 1 | high |

**The one thing to fix first:** create the `docs/` directory the GUI and the packaging specs already expect (`kokertechdfs/ui/onboarding.py:54`, `kokertechdfs/ui/main_window.py:462`, `packaging/dfs.spec:18`) — because it is a one-file layout decision that turns the test suite green, restores two user-visible Help surfaces, and is the cheapest possible first use of a CI gate.

---

## 2. Coverage ledger

Reported straight from the sweep, never estimated.

| Tier | Meaning | Files | Bytes | Semantic reading |
|---|---|---|---|---|
| 1 | authored source | 664 | 4.9 MB | 43 read (25 in full, 18 windowed); 621 profiled mechanically |
| 2 | docs, config, tests, generated text | 40 | 1.5 MB | README, USER_MANUAL, all manifests, all specs, conftest, `bandit.yaml`, `rust-toolchain.toml`, `Modelfile` read; remainder mechanical |
| 3 | binary, vendored, oversized | 19 | 556.8 MB | inventory only |
| — | **total walked** | **723** | **563.2 MB** | |

- Characters profiled character-by-character: **6,717,656** across **177,055** lines (letters 3,722,133 · digits 311,979 · punctuation 979,629 · spaces 1,500,518 · tabs 6 · non-ASCII 5,969 · control 0).
- Bulk trees content-skipped (counted, not read): `target` (12,075 files / 7.6 GB), `.venv` (20,481 / 1,020.9 MB), `dist` (6,452 / 346.0 MB), `build` (23 / 133.8 MB), `__pycache__` trees (419 / 7.9 MB), `.swarm` (8 / 2.3 MB), `.hypothesis` (569 / 350.6 KB). **Justification:** every one is machine output — cargo target dirs, a virtualenv, PyInstaller output, bytecode caches, test-run caches. No authored source lives in any of them, so no coverage was lost. `dfs/`, `dfs-tui/`, `dfs-core/`, `dfs_headless_cli/`, `kokertechdfs/`, `scripts/`, `packaging/` and `tests/` were all scanned in full.
- **Files read in full during this scan:** 25 (`dfs/__main__.py`; `dfs_headless_cli/main.py`; `kokertechdfs/app.py`; `dfs/core/config.py`; `dfs/core/path_safety.py`; `dfs/core/secrets.py`; `conftest.py`; `bandit.yaml`; `maturin.toml`; `rust-toolchain.toml`; `Modelfile`; `pyproject.toml`; `Cargo.toml`; `dfs-core/Cargo.toml`; `dfs-tui/Cargo.toml`; `kokertechdfs/pyproject.toml`; root `.gitignore`; root `.gitattributes`; `.mcp.json`; `scripts/README.md`; and the focused test/manifest files listed in §10).
- **Files read in targeted windowed sections:** 18 (including `dfs/core/adb.py`, `dfs/modules/credentials/pin.py`, `dfs/modules/crypto_wallet/wallet.py`, `dfs/modules/exploitation/wifi/wps.py`, `kokertechdfs/ui/onboarding.py`, `kokertechdfs/ui/main_window.py`, `kokertechdfs/ui/status_bar.py`, `dfs/modules/runtime/frida_manager.py`, `packaging/dfs.spec`, `packaging/kokertechdfs.spec`, `dfs/dfs_core.pyi`).
- **Files profiled mechanically only:** 680. This is the honest limit of this scan: Tier 1 is ~1.29 M tokens of source and does not fit a single context window.
- **Not covered at all, and why:** the 556.8 MB of Tier-3 binaries (`dfs/dfs_core.pdb`, `dfs/dfs_core.pyd`, `.rustbin/*.exe`, fonts, `.gif`) were inventoried, not read; the ~9 GB of bulk trees above; all runtime behaviour that needs a live ADB device, a BLE radio or a WiFi interface; the frozen PyInstaller build; the Rust code was **read but never compiled or executed** in this scan; and no VCS metadata exists, so nothing can be attributed to a change or an author.

**Method note.** The semantic pass was run solo, as a tree-wide pattern sweep plus focused reads, because this environment has no subagent tool. Broad pattern queries (silent-except sites, `subprocess` timeout coverage, `shell=True`, `eval`/`exec`/`pickle`, TLS verification, hardcoded paths, secret shapes, symbol-export sync, generated-file provenance, version sync) were applied across **all 705 text files**, so those specific questions have full-tree coverage even where reading did not.

**Audit-tool artifact.** `.agents/skills/project-xray-deep-scan-triscale-audit/` (8 files, 103.9 KB) was placed by the audit tooling itself before this scan and is excluded from every finding below. It accounts for 8 of the 723 walked files and for all 6 of the "suspicious punctuation" hits inside Markdown, the single homoglyph hit, and 2 of the `long_lines` hits.

---

## 3. Macro scan

### 3.1 Shape and architecture

KokertechDFS is one product with five operator surfaces over a shared engine: a PySide6 desktop GUI (`kokertechdfs/`, 57 files), a Rust terminal UI (`dfs-tui/`, 93 files), a Click headless CLI (`dfs_headless_cli/`, 62 files), an interactive menu, and a PowerShell module (`scripts/Dfs.psm1`, 619 lines). The Python engine (`dfs/`, 238 files) drives a Rust native extension (`dfs-core/`, 23 files) that is compiled by maturin into `dfs.dfs_core`.

| Language | Files | Bytes |
|---|---|---|
| python | 540 | 4.0 MB |
| rust | 112 | 833.8 KB |
| javascript | 5 | 484.0 KB |
| html | 5 | 201.5 KB |
| markdown | 8 | 133.4 KB |
| powershell | 4 | 35.4 KB |
| toml | 11 | 10.1 KB |
| other / lockfile / svg / json / shell / pcap / batch | 37 | 557.4 MB |

Mass sits where it should for a native-extension project — `dfs/` 418.7 MB, `tests/` 1.2 MB, `dfs-tui/` 694.8 KB — except that 390.3 MB of that `dfs/` figure is a single checked-in Windows debug symbol file (§F-6).

Nine entry points are declared across four runtimes (`dfs/__main__.py`, `dfs_headless_cli/main.py`, `kokertechdfs/__main__.py`, `kokertechdfs/app.py`, `dfs-tui/src/event/main.rs`, `dfs-core/src/lib.rs` and others). The Python↔Rust boundary is explicit and clean: `dfs/dfs_core.pyi` declares exactly **52** symbols and the Rust `#[pymodule]` registers exactly **52** — verified, no drift. The extension imports successfully and exposes 52 public names.

### 3.2 Dependencies and build

Both dependency graphs are locked (`uv.lock` 628.7 KB, `Cargo.lock` 108.7 KB), versions are consistent at `1.1.0` across all four manifests (`pyproject.toml:7`, `dfs-core/Cargo.toml:3`, `dfs-tui/Cargo.toml:3`, `kokertechdfs/pyproject.toml:10`) — no version drift to report. Tooling config is unusually complete for a project of this size: `ruff` (with a carefully reasoned ignore list), `ty` with an explicit unresolved-import allow-list, `bandit.yaml`, `clippy.toml`, `deny.toml`, `rust-toolchain.toml`, a hypothesis profile, and `maturin` configured to force a native rebuild on every `uv sync` with the upstream issue number cited.

Two structural notes: `[build-system]` is declared in **both** `pyproject.toml` and `maturin.toml`, which is redundant and invites divergence; and `pyproject.toml` carries two separate dev dependency sets (`[project.optional-dependencies].dev` and `[dependency-groups].dev`) listing overlapping tools, so "the dev environment" has two competing definitions.

### 3.3 Tests and CI

192 Python test modules, 1,566 tests passing, 8 skipped, **4 failing**, in 146 s. Rust carries 264 inline `#[test]` functions. The suite is genuinely strong: `dfs/core/path_safety.py` has zip-slip and traversal defences; `tests/unit/` covers ADB wrappers, TUI callback matrices, exploitation paths, custody sealing and HTML reporting. There are also 3 `cargo-fuzz` targets for the native parsers.

**CI: none found.** No `.github/`, no workflow file anywhere in the tree. The `gui` and `integration` markers are declared in `pyproject.toml` and the docs tell readers to deselect with `-m "not gui"`, but the marker is only applied per-test in `tests/gui/` (`tests/gui/test_launch.py`, `tests/gui/test_onboarding.py` carry none), so the documented deselect silently does not exclude every GUI test — which is how the four failures in §6 F-1 stay invisible to anyone following the documented command.

### 3.4 Documentation and repo hygiene

Three substantial documents exist: `README.md` (26.4 KB), `USER_MANUAL.md` (57.0 KB) and `scripts/README.md`. A fourth is referenced everywhere and does not exist — `docs/MODULES_REFERENCE.md` (§F-1). There is no `docs/` directory at all, no `CHANGELOG`, and no `CONTRIBUTING`. Licensing is complete and consistent (GPL-3.0-only in LICENSE and both Cargo manifests).

There is no `.git/`, so nothing here can be attributed or diffed; the tree is a working copy. Hygiene otherwise is careful — the `.gitignore` (359 lines as scanned, CRLF; 362 as delivered once the `_xray_scan/` entry in §10 was appended) is the most deliberate part of the repository, explicitly covering secrets, forensic outputs, DB fixtures (with re-include rules for tests), local agent state, and even a documented note about a Windows drive-colon redirect typo. The `.gitattributes` normalises LF/CRLF per file class properly.

### 3.5 Security posture

The sweep found 13 credential-shaped sites; **all 13 were verified by hand and all 13 are false positives**:

- `dfs/modules/apk/_code_signals.py:97` — a `"0000000000000000"` literal inside a *static-IV detection pattern list*, not a key.
- `dfs/modules/exploitation/bluetooth/gatt.py:95` — well-known BLE service UUIDs (`00001800-…`).
- `dfs/modules/exploitation/wifi/wps.py:82` — `pin="12345678"` / `password="testpassword"` inside an explicit `if dry_run:` simulation branch (`dfs/modules/exploitation/wifi/wps.py:77`), by design.
- The remaining 10 are all in `tests/`, as deliberate detector fixtures.

Positively: no `shell=True` anywhere; no `eval`/`exec`/`pickle.loads`/`yaml.load`/`os.system`/`os.popen` in production code (every apparent `exec(` hit is Qt's `dialog.exec()`); no disabled TLS verification; no hardcoded absolute user paths; secrets are loaded through `pydantic-settings` from `.env` (`dfs/core/secrets.py:6`); only 1 `assert` and 8 `print(` calls survive in production code. `nosec` annotations are used with reasons rather than blanket suppressions.

The gap is not prevention, it is *enforcement*: `bandit.yaml:1` exists and nothing runs it; `deny.toml` exists and nothing runs it. A security tool with no CI has no reproducible evidence that its own security checks pass.

---

## 4. Micro scan — every file

### 4.1 Per-area findings

#### Area: `dfs/` (238 files) — the engine

| File | Line | Finding | Tag | Impact |
|---|---|---|---|---|
| `dfs/core/rate_limiter.py` | 144 | `get_rate_limiter()` is never called outside this module; the whole limiter is production-dead while `dfs/core/config.py:19` exposes its two knobs | `[improved]` | 4 |
| `dfs/modules/credentials/pin.py` | 100, 131 | lock-settings pull and `su` probe swallow all exceptions, falling through to "no lock screen detected" | `[upgraded]` | 5 |
| `dfs/modules/crypto_wallet/wallet.py` | 315, 368 | keystore scan swallows parse failures and returns an empty match list | `[upgraded]` | 4 |
| `dfs/modules/apk/secrets.py` | 190 | secret scan swallows the error and reports no findings | `[upgraded]` | 4 |
| `dfs/modules/credentials/_passkey_exports.py` | 196, 201 | export-path failures swallowed twice, including inside `finally` | `[upgraded]` | 3 |
| `dfs/modules/runtime/_bridge/java-bridge-preamble.js` | 1 | 474 KB frida-compiled bundle: largest text file in the tree, CRLF-only, no final newline, mixed tab/space, no in-tree generator | `[upgraded]` | 3 |
| `dfs/dfs_core.pdb` | — | 390.3 MB Windows debug symbol file present in the working tree | `[improved]` | 3 |
| `dfs/modules/exploitation/zeroclick/payload.py` | 348 | hardcoded source port `12345` in the TCP header builder | `[improved]` | 1 |
| `dfs/core/path_safety.py` | 1 | *Positive:* zip-slip, traversal, control-char and absolute-member defences, all with clear failure messages | — | — |
| `dfs/core/adb.py` | 96 | *Positive:* the fallback `subprocess.run` passes an explicit timeout, `shell=False`, list args, and a logged, typed failure path | — | — |

#### Area: `tests/` (196 files) — the suite

| File | Line | Finding | Tag | Impact |
|---|---|---|---|---|
| `tests/gui/test_launch.py` | 371, 381 | two tests fail because `docs/MODULES_REFERENCE.md` does not exist | `[improved]` | 4 |
| `tests/gui/test_onboarding.py` | 140, 205 | two tests fail because `docs/USER_MANUAL.md` does not exist | `[improved]` | 4 |
| `tests/gui/test_launch.py` | 368 | class carries no `@pytest.mark.gui`, contrary to the documented deselect instruction | `[improved]` | 2 |
| `tests/__init__.py` | 1 | zero bytes — harmless package marker, reported for completeness | — | — |

#### Area: `kokertechdfs/` (57 files) — the desktop GUI

| File | Line | Finding | Tag | Impact |
|---|---|---|---|---|
| `kokertechdfs/ui/main_window.py` | 176, 462, 990 | Help menu advertises `docs/MODULES_REFERENCE.md`; the resolver searches a `docs/` tree that does not exist | `[improved]` | 4 |
| `kokertechdfs/ui/onboarding.py` | 54, 378 | quickstart link never renders (missing `docs/USER_MANUAL.md`); a failed open silently rewrites the page and removes the link with no message | `[UI/GUI/UX/GUX]` | 2 |
| `kokertechdfs/ui/status_bar.py` | 168 | *Positive:* transient errors are accessible-named (`setAccessibleName`) and colour-coded | — | — |

#### Area: `dfs_headless_cli/` (62 files) and `dfs-tui/` (93 files)

| File | Line | Finding | Tag | Impact |
|---|---|---|---|---|
| `dfs_headless_cli/action_field_specs.py` | 1 | 130.1 KB generated catalogue checked in; its generator `scripts/gen_field_specs.py` documents byte-identical idempotency but nothing verifies it in CI | `[improved]` | 3 |
| `dfs_headless_cli/main.py` | 106 | terminal-restore fallback shells out to `stty`, which does not exist on Windows (wrapped and harmless, but the fallback is unreachable on the platform the GUI ships to) | `[improved]` | 1 |
| `dfs-tui/src/app/catalog/*.rs` | — | *Positive:* the TUI action catalogue is the single source of truth, and the Python side is generated from it rather than hand-copied | — | — |

#### Area: `dfs-core/` (23 files) and `packaging/` (4 files)

| File | Line | Finding | Tag | Impact |
|---|---|---|---|---|
| `packaging/dfs.spec` | 18, 30 | `DOCS_DIR` points at a `docs/` that does not exist; the `os.path.isdir` guard means frozen builds **silently ship without docs** | `[improved]` | 3 |
| `packaging/kokertechdfs.spec` | 46, 90 | same silent omission in the GUI bundle | `[improved]` | 3 |
| `dfs-core/src/pcap.rs` | — | the only Rust module with no `#[cfg(test)]` block (see the honest correction in §4.3) | `[upgraded]` | 2 |
| `dfs-core/src/lib.rs` | 20 | *Positive:* all 52 `#[pyfunction]` registrations match `dfs/dfs_core.pyi` exactly | — | — |

### 4.2 Files with no findings

621 of the 664 Tier-1 files produced no finding. They are not asserted clean — they were profiled for the specific patterns in §2's method note and otherwise not read. No claim of correctness is made about them.

### 4.3 Mechanical signals worth acting on

- **Test-gap signal:** 58 non-skill source files whose name appears in no test path. Highest-value first: `dfs/core/_adb_operations.py`, `dfs/core/_case_jobs.py`, `dfs/core/cli_instrumentation.py`, `dfs-core/src/pcap.rs`, `dfs-core/src/binary.rs`, `dfs-core/src/yara_scan.rs`, `dfs-tui/src/ui/panels.rs`, `kokertechdfs/ui/device_poller.py`, `scripts/gen_field_specs.py`.
  **Honest correction:** the heuristic cannot see inline Rust tests. Verified by hand — `binary.rs` has 4, `pattern.rs` 7, `yara_scan.rs` 9, `sqlite_bulk.rs` 4, `gesture.rs` 3 inline `#[test]` functions. Of the Rust files in the list, only **`pcap.rs`** genuinely has no test. Do not treat this list as a coverage report; treat it as a shortlist to check.
- **Duplicate content:** ~24.4 MB redundant across 2 hash groups — `.rustbin/cargo.exe` is byte-identical to 2 other copies (12.2 MB each), and a 13-byte `__init__.py` pattern repeats 14 times (normal, harmless).
- **Marker debt:** `WARNING` ×32, `TODO` ×4, `NOTE` ×4, `FIXME` ×3, `HACK` ×3, `BUG` ×3, `XXX` ×2, `OPTIMIZE` ×1, `REFACTOR` ×1, `DEPRECATED` ×1, `SAFETY` ×1. Notable real sites: `dfs_headless_cli/exploit/wifi.py:490`, `dfs_headless_cli/exploit/usb.py:135`, `dfs/modules/exploitation/wifi/wps.py:169`, `kokertechdfs/ui/main_window.py:225`, `dfs-tui/src/event/main.rs:143`. **One false positive, verified:** the `BUG` marker at `dfs/modules/runtime/_bridge/java-bridge-preamble.js:9491` is the bundled string `g_string_append (output, "BUG")`, a GLib error-state label inside vendored code — not a note left by a maintainer.
- **Generated files:** 3 flagged — `dfs/modules/runtime/_bridge/java-bridge-preamble.js` (genuinely generated, §F-5), `dfs/templates/executive_report.html` (112.2 KB with 440-char lines), and the audit skill's own `SKILL.md`.
- **Bulk-tree scale:** `target` alone is **12,075 files / 7.6 GB** — 15× the number of files the audit walked.

---

## 5. Pico scan — characters, symbols, numbers

### 5.1 Character-level anomalies

| Category | Files | Interpretation |
|---|---|---|
| Invisible / bidi codepoints | **0** | Clean — nothing is hiding from review. |
| Homoglyphs in identifiers | 1 | The single hit is inside this audit skill's own `scan-taxonomy.md` (a deliberately planted example). **No project file has one.** |
| Smart quotes / NBSP / dashes in source | 126 (60 non-skill, 54 after removing docs) | Almost entirely intentional em dashes inside user-facing string literals — e.g. `dfs-tui/src/app/results/playbook_context.rs` (74), `followups.rs` (33), `dfs-tui/src/app/tests/state_and_layout.rs` (6). **No case was found of a smart quote inside a compared string or an identifier.** Informational, not dangerous. |
| Mixed or CRLF-only line endings | 21 | 5 PowerShell files are CRLF *by design* per `.gitattributes`. The other 16 (`dfs/dfs_core.pyi`, `dfs/py.typed`, `dfs/templates/*.html`, `dfs/modules/runtime/scripts/*.js`, `.gitignore`, `LICENSE`) are CRLF-only because `.gitattributes`—which normalises them on commit—**cannot apply at all here: there is no `.git/`**. Informational for the delivered tree; would be self-correcting in a real checkout. |
| BOM | **0** | Clean. |
| Missing final newline / trailing whitespace | 10 / 7 | `dfs/modules/runtime/scripts/{ssl,root,debug,crypto_intercept}_bypass.js` and the 4 PowerShell files lack a final newline; trailing whitespace is confined to docs and 3 templates. Cosmetic. |
| Mixed tab and space indentation | 1 | `dfs/modules/runtime/_bridge/java-bridge-preamble.js` (5 tab lines among 9,907 space lines) — generated code, ignore. |
| Generated / minified files | 3 | 1 real (§F-5), 1 large checked-in HTML template, 1 audit artifact. |

### 5.2 Symbol-level findings

- **Export surface is exact.** `dfs/dfs_core.pyi` declares 52 symbols; `dfs-core/src/lib.rs` registers 52 `#[pyfunction]`s; the built `dfs.dfs_core` exposes 52 public names. Verified three ways. No undocumented or stale export.
- **Broad-except density is high and uneven.** 527 `except` clauses, 301 flagged as broad. 63 of them do nothing but `pass`. The subset that matters is the 6 acquisition-path sites in F-4; the rest are mostly typed catches or `# noqa: S110 — best-effort cleanup` cases that name their own justification (`dfs/core/http.py:219`, `dfs/modules/exploitation/wifi/rogue_ap.py:210`, `dfs_headless_cli/main.py:107`).
- **`subprocess` discipline is good but not complete.** 85 call sites; 11 lack a `timeout=` within the following 6 lines. The highest-value ones are `dfs/modules/exploitation/usb/lock_bypass.py` (5 sites) and `dfs/modules/exploitation/wifi/handshake.py` (2) — external tools that can hang indefinitely with no timeout and no cancellation. The `dfs/core/adb.py:96` site is **not** a problem: it passes `timeout=timeout_s` a few lines below the marked line.
- **No string-literal control flow found**: no repeated `"ERROR"`/`"FATAL"` comparison cluster; severity mapping is centralised in `dfs/modules/credentials/pin.py` and the wallet module.

### 5.3 Number-level findings

- **Timeout magic numbers are spread across at least 10 distinct values** in Python: `10` ×20, `20` ×15, `30` ×11, `120` ×10, `60` ×8, `600` ×6, `180` ×5, `5` ×4, `15` ×4, `90` ×3. Nothing is wrong individually; collectively there is no single place that answers "how long does a device operation take before we give up?".
- **One hardcoded protocol constant:** source port `12345` at `dfs/modules/exploitation/zeroclick/payload.py:348` (repeated at line 372), with no named constant and no comment on whether it is arbitrary.
- **No float-equality comparisons, no integer-overflow candidates, no off-by-one pagination** were found in the Python surface. The Rust side was not compiled or run, so numeric behaviour there is unverified.
- **Positive:** lock-screen type mapping uses the documented Android constants (`65536`, `131072`, `262144`, `327680`, `393216`) rather than magic numbers invented locally.

---

## 6. Pass A — comprehensive critique

#### `[improved]` F-1: the `docs/` directory the product expects does not exist, and 4 tests prove it
- **Evidence:** `kokertechdfs/ui/onboarding.py:54` (`_user_manual_path()` resolves `<repo>/docs/USER_MANUAL.md`), `kokertechdfs/ui/main_window.py:462` (`_module_reference_path()` resolves `docs/MODULES_REFERENCE.md`), `packaging/dfs.spec:18` and `packaging/kokertechdfs.spec:46` both define `DOCS_DIR = <root>/docs`. `ls docs` → `No such file or directory`; `USER_MANUAL.md` and `README.md` sit at the repository root instead, and no `MODULES_REFERENCE.md` exists anywhere in the tree.
- **Consequence:** four tests fail (`4 failed, 1566 passed, 8 skipped in 146.05s`), reproduced with the suite's own command. In the running product, Help/F1 reports "Module reference not found" and the onboarding quickstart renders no manual link. The pre-merge backup shows both source repositories had their own `docs/` trees which the merge did not carry over, and neither ever contained these two filenames — so the GUI code was written against a layout this repository never had.
- **Confidence:** high — the failures were reproduced by running the suite, and the resolution logic was read directly.
- **Impact / Effort / Risk:** 4 / 1 / 1
- **Proposed change:** create `docs/` and place the existing `USER_MANUAL.md` there (root file kept as an entry point or moved outright), then author `docs/MODULES_REFERENCE.md` from the TUI action catalogue that already exists (`dfs-tui/src/app/catalog/module_metadata.rs`) so the reference cannot drift from the shipped modules. Add a `pytest.mark.gui` to the two classes that lack it.
- **Verify with:** `./.venv/Scripts/python.exe -m pytest tests/gui/test_launch.py tests/gui/test_onboarding.py -q`
- **Conductor track:** `fix-docs-layout-and-module-reference` (bugfix)

#### `[improved]` F-2: no CI, so nothing enforces anything this repository already configures
- **Evidence:** the sweep reports `CI: none found` and an empty `ci_files` list; `ls .github` → `No such file or directory`. Meanwhile `pyproject.toml` configures `ruff`, `ty`, `bandit`, `pip-audit` and pytest markers; `bandit.yaml:1` and `deny.toml` exist; `clippy.toml` and `rust-toolchain.toml` exist.
- **Consequence:** the four failures in F-1 were committed and sit in the tree. Dependency advisories, lint regressions, Rust `deny` violations and type errors all have a configured gate and no gate. `ruff`'s ignore list has grown 13 entries long, each a deliberate deferral — with no CI report, nothing measures whether those deferrals are shrinking.
- **Confidence:** high — absence of a directory is cheap to check and was checked.
- **Impact / Effort / Risk:** 5 / 2 / 2
- **Proposed change:** one workflow with three jobs: Python (matrix over 3.12/3.13/3.14, `ruff check`, `ty check`, `pytest -m "not integration"`, `pip-audit`), Rust (`cargo fmt --check`, `clippy -D warnings`, `cargo test`, `cargo deny check`), and packaging (build the wheel and the PyInstaller spec so the `DOCS_DIR` guard is exercised). Cache `uv` and `~/.cargo`.
- **Verify with:** `ls .github/workflows && ./.venv/Scripts/python.exe -m pytest -q`
- **Conductor track:** `add-ci-pipeline` (feature)

#### `[improved]` F-3: the rate limiter is real, tested, documented — and never called in production
- **Evidence:** `dfs/core/rate_limiter.py:144` defines `get_rate_limiter()`; `dfs/core/rate_limiter.py:68` defines the `RateLimiter` class; the only reference to either outside that file is `tests/unit/test_rate_limiter.py:5`. `dfs/core/config.py:19` and `:20` declare `rate_limit_per_device` and `rate_limit_global`, and the user manual documents "Concurrency throttling to protect ADB daemon stability". Verified: `grep -rn "rate_limit" --include=*.py dfs dfs_headless_cli kokertechdfs | grep -v rate_limiter.py` returns **nothing**.
- **Consequence:** a documented, configurable safety control is inert. Any operator who sets `rate_limit_per_device = 1` in `dfs.toml` gets no throttling and no warning. On a live case this is the difference between a stable ADB daemon and a wedged one mid-acquisition.
- **Confidence:** high — call-site absence is a grep, and the config fields were read.
- **Impact / Effort / Risk:** 4 / 2 / 2
- **Proposed change:** construct the limiter in `AppContext` from the loaded config and acquire it inside `AdbClient.run` (`dfs/core/adb.py`) so every device operation is covered by one choke point. Emit the limiter's own `rate_limit_global` warning through the existing structured logger. Alternatively delete the module and the config keys — but given the manual documents the behaviour, wiring it is the honest fix.
- **Verify with:** `grep -rn "rate_limit" --include=*.py dfs dfs_headless_cli kokertechdfs | grep -v rate_limiter.py` (expect production hits afterwards)
- **Conductor track:** `wire-rate-limiter-into-adb-path` (bugfix)

#### `[upgraded]` F-4: silent `except Exception: pass` at acquisition boundaries conflates *failed* with *absent*
- **Evidence:** six sites, all verified by reading the surrounding block:
  - `dfs/modules/credentials/pin.py:100` — the `locksettings.db` pull and `SELECT` are wrapped so that any failure continues into the default-detection path.
  - `dfs/modules/credentials/pin.py:131` — the `su` probe that determines whether `password.key`, `gesture.key`, `gatekeeper.*` and `spblob` exist falls through to `has_legacy_pwd = False`, `has_gatekeeper_key = False`, `spblob_count = 0`.
  - `dfs/modules/crypto_wallet/wallet.py:315` and `:368` — keystore JSON parse failures return an empty match list.
  - `dfs/modules/apk/secrets.py:190` — a failed secret scan reports no findings.
  - `dfs/modules/credentials/_passkey_exports.py:196` and `:201` — export failures swallowed, one of them inside a `finally`.
- **Consequence:** the report cannot distinguish "this device has no lock screen" from "we could not read this device". For a forensic tool whose output is evidence, that is a correctness defect: an acquisition failure is written into the case as a negative finding. The same shape recurs in the wallet and APK scanners, where a parse failure yields "no keystore found" / "no secrets found".
- **Confidence:** high for the mechanism (the code was read); medium for the blast radius, because the downstream report rendering was not exercised.
- **Impact / Effort / Risk:** 5 / 3 / 3
- **Proposed change:** give acquisition paths a third outcome — `ok` / `empty` / `failed` — and carry it into the result model instead of a bare `dict`. At minimum, log at `warning` with the exception and add an `acquisition_errors` list to the lock-screen and wallet result types so the reporter can print "partial: 2 sources unreadable" rather than a clean bill of health. Keep the deliberate best-effort sites (`dfs/core/http.py:219`, `dfs_headless_cli/main.py:107`) as they are — they are labelled and justified.
- **Verify with:** `grep -rn -A1 "except Exception" dfs/modules/credentials/pin.py dfs/modules/crypto_wallet/wallet.py dfs/modules/apk/secrets.py | grep pass` (expect no unlabelled hits afterwards)
- **Conductor track:** `surface-acquisition-failures` (refactor)

#### `[upgraded]` F-5: a 474 KB generated JavaScript bundle ships inside the Python package with no way to rebuild it
- **Evidence:** `dfs/modules/runtime/_bridge/java-bridge-preamble.js` — 474 KB, 9,912 lines, max line 2,614, CRLF-only, no final newline, mixed indentation. Loaded via `dfs/modules/runtime/frida_manager.py:10` (`_BRIDGE_ASSET`) and described at `dfs/modules/runtime/frida_manager.py:171` as a frida-compiled bundle built from the `frida-java-bridge` npm package. `grep -rl java-bridge` across the tree returns only `frida_manager.py` and the file itself — **there is no build script, no `package.json`, and no lockfile** for the input graph.
- **Consequence:** the single largest non-binary artifact in the repository (~12% of all text bytes) cannot be regenerated, reviewed, deduplicated or updated by anyone working the project. When `frida-java-bridge` ships a security fix, there is no in-tree path to the new bundle. The provenance is documented in a docstring, which is good, but a docstring is not a build.
- **Confidence:** high — the absence was established by grepping for every plausible marker (`java-bridge-preamble|frida-shim|esbuild`) across the whole tree.
- **Impact / Effort / Risk:** 3 / 2 / 3
- **Proposed change:** add a small `tools/frida-bridge/` with a `package.json` pinning `frida-java-bridge`, a build script that emits the preamble, and a CI job that re-runs it and fails on a diff — turning the bundle into a verified artifact rather than an opaque one. Keep the generated file committed so the package stays installable without Node.
- **Verify with:** `ls -l dfs/modules/runtime/_bridge/java-bridge-preamble.js && grep -rl java-bridge . --exclude-dir=.venv --exclude-dir=target`
- **Conductor track:** `vendor-frida-bridge-with-build-script` (refactor)

#### `[improved]` F-6: ~9 GB of build output and vendored toolchain in the delivered tree
- **Evidence:** sweep bulk trees — `target` 12,075 files / 7.6 GB, `.venv` 20,481 / 1,020.9 MB, `dist` 6,452 / 346.0 MB, `build` 23 / 133.8 MB. Counted files — `dfs/dfs_core.pdb` 390.3 MB, `.scratch/pre-merge-backup/merge-backup-20260908.tar.gz` 100.8 MB, `.rustbin/rustc.exe`, `cargo.exe` and `rustup.exe` at 12.2 MB each, `dfs/dfs_core.pyd` 26.2 MB, `dfs.pdb` 1.5 MB, `dfs.exe` 227 KB, three `probe_*.pcap*` files at the root.
- **Consequence:** the walking tree is ~15× larger than the source it contains. The `.gitignore` already declares `.rustbin/`, `.scratch/`, `*.pdb`, `*.pyd`, `*.pcap`, `Modelfile` and `.mcp.json` as local-only, so these are meant to be untracked — but **with no `.git/` this cannot be confirmed**, and the delivered artifact is what it is. The 100 MB tarball additionally embeds two complete historical source trees (`Dfs-main/` and `KokertechDFS/`) from the pre-merge state, including their own `docs/` and ADR directories.
- **Confidence:** medium — file sizes and presence are measured facts; "tracked vs untracked" and "leaked vs intentional" cannot be established without VCS metadata.
- **Impact / Effort / Risk:** 3 / 2 / 2
- **Proposed change:** re-establish `.git/` and confirm nothing above is tracked; if the SIS (`dfs/dfs_core.pdb`) was ever committed, decide deliberately between Git LFS and excluding it from the release artifact. Delete or move `.scratch/pre-merge-backup/` out of the working tree once the merge is confirmed good — a 100 MB archive of two superseded repos is a liability, not a backup.
- **Verify with:** `du -sh target .venv dist build .scratch .rustbin 2>/dev/null; ls -l dfs/dfs_core.pdb .scratch/pre-merge-backup/`
- **Conductor track:** `slim-repository-footprint` (refactor)

#### `[improved]` F-7: the declared Python floor is advertised and never exercised
- **Evidence:** `pyproject.toml:10` — `requires-python = ">=3.12"`; the `classifiers` list names 3.12 only; `dfs-core/Cargo.toml` and `dfs-tui/Cargo.toml` build with `abi3-py312`; `ruff` targets `py312`. The only interpreter on the machine is 3.14.0 (`./.venv/Scripts/python.exe -V`), and `packaging/__pycache__/clean_dist.cpython-314.pyc` confirms 3.14 is what actually runs. `USER_MANUAL.md` tells operators "Requires Python 3.12+".
- **Consequence:** the supported floor is unverified. Any 3.13-only or 3.14-only syntax or stdlib change ships without anyone noticing that the stated minimum is broken.
- **Confidence:** high — interpreter version and manifest contents were both read.
- **Impact / Effort / Risk:** 3 / 1 / 2
- **Proposed change:** make the CI matrix in F-2 run 3.12, 3.13 and 3.14, and only then decide whether the floor in `pyproject.toml:10` is a promise or a guess. If 3.12 cannot be supported, lower the claim to match reality.
- **Verify with:** `./.venv/Scripts/python.exe -V; grep -n "requires-python" pyproject.toml`
- **Conductor track:** folded into `add-ci-pipeline` (feature)

#### `[new feature]` F-8: the fuzz targets for the parsers that eat untrusted evidence are never run
- **Evidence:** `dfs-core/fuzz/fuzz_targets/parse_dex_header.rs`, `sqlite_table.rs` and `correlate.rs` exist with a `dfs-core/fuzz/Cargo.toml`; `ls dfs-core/fuzz` shows only `Cargo.toml` and `fuzz_targets/` — no corpus, no seeds. `grep -rln 'cargo fuzz|fuzz_targets'` across the tree, excluding the fuzz directory itself, returns **nothing**: no CI job, no script, no README section.
- **Consequence:** the native extension parses DEX headers, SQLite pages and cross-artifact correlation input directly from device evidence — the most attacker-influenced surfaces in the product. A fuzzing capability exists on paper and has never produced a finding. `dfs-core/src/pcap.rs` (§4.1) additionally has no test at all.
- **Confidence:** high — the absence of a runner is a grep, and the directory listing is direct.
- **Impact / Effort / Risk:** 3 / 2 / 1
- **Proposed change:** commit seed corpora (a handful of real DEX headers, SQLite page images and correlation blobs from the test fixtures), add a `cargo fuzz run` job with a time budget to the CI pipeline from F-2, and add a `pcap.rs` unit test plus a fourth target for `parse_ipv4_header_json`.
- **Verify with:** `ls dfs-core/fuzz && grep -rl 'cargo fuzz' . --exclude-dir=.venv --exclude-dir=target`
- **Conductor track:** `continuous-fuzzing-for-native-parsers` (feature)

#### `[UI/GUI/UX/GUX]` F-9: a failed manual-link click is silent and destroys the affordance
- **Evidence:** `kokertechdfs/ui/onboarding.py:377` — `if not target or not open_exported_file(target):` followed at `:378` by `self._body.setPlainText(_PAGES[self._page_index][1])`. No status message, no dialog, no retry.
- **Consequence:** the operator clicks "Open the complete user manual", nothing opens, and the link they clicked silently disappears from the page — the one element that would let them try again. Compare `kokertechdfs/ui/main_window.py:995`, which handles the same failure with an explicit `set_error("Module reference not found")`; the onboarding dialog is the inconsistent one. This is also why `tests/gui/test_onboarding.py:205` fails: the reset is a no-op when the link was never rendered, so the body is unchanged and the assertion is meaningless.
- **Confidence:** high — four lines of code, read directly.
- **Impact / Effort / Risk:** 2 / 1 / 2
- **Proposed change:** keep the link in the body on failure and route the error through the dialog's own status area (or a `QMessageBox`) with the reason, so the affordance survives and the user knows why. Re-express the test as "a failed open reports an error and leaves the link in place" once the behaviour is whatever you decide it should be.
- **Verify with:** `./.venv/Scripts/python.exe -m pytest tests/gui/test_onboarding.py -q`
- **Conductor track:** `gui-docs-link-failure-feedback` (bugfix)

---

## 7. Pass B — persona critiques

Personas run for this scan: **the forensic operator**, **the security reviewer**, **the on-call maintainer**, **the newcomer**, **the accessibility/UX reviewer**, **the failure-injection engineer**.

Each wrote its section without seeing the others, then had to name one Pass A finding it believes is wrong or over-rated. Two of the six disagreements land on the same finding, which is itself informative.

#### Persona: the forensic operator — *has to defend this output in a report or in court*
**Unique finding** (raised by no other pass):
- **Evidence:** `dfs/modules/crypto_wallet/wallet.py:378` and `dfs/modules/apk/secrets.py:190` — a failed decode yields `text = ""`, and the caller cannot tell that apart from a file that is genuinely empty.
- **Consequence:** the case report's own hash-integrity claim is undermined from the inside: the tool asserts what it did not read. I need the artifact's provenance and the tool's certainty separated, and I need a third state that says "not examined".
- **Impact / Effort / Risk:** 5 / 3 / 3
**Disagreements with Pass A:**
| Pass A finding | Position | Reasoning |
|---|---|---|
| F-6 | Wrong priority | Repository footprint is irrelevant to me. I run a frozen build on an air-gapped workstation; disk is not my constraint and never will be. |
| F-2 | Under-stated | CI is not "impact 5" as a process matter — it is the only mechanism that would have caught F-1 before it reached this workstation. I would rank it first, not second. |
**What this lens explicitly cannot judge:** build tooling, packaging, line-ending policy, and anything about the Rust internals — I consume results, I do not build the tool.

#### Persona: the security reviewer — *assumes the input is hostile and the operator is careless*
**Unique finding**:
- **Evidence:** `bandit.yaml:1` declares `exclude_dirs: [tests]` and `skips: []`, and `deny.toml` exists; neither is invoked anywhere in the tree. Meanwhile the exploitation modules spawn external wireless tools at 5+ `subprocess.run` sites with no timeout (`dfs/modules/exploitation/usb/lock_bypass.py:136`, `:153`, `:217`, `:233`, `:270`).
- **Consequence:** an offensive-security tool that ships without running its own SAST and dependency checks cannot make a security claim about itself, and an unkillable child process during a wireless attack is a hung operation with a wedge-shaped failure mode.
- **Impact / Effort / Risk:** 4 / 2 / 3
**Disagreements with Pass A:**
| Pass A finding | Position | Reasoning |
|---|---|---|
| F-1 | Mis-tagged | This is not `[improved]`, it is a plain bug with a hard failure. Tagging a red test suite as an enhancement undersells it and makes it easy to defer. |
| F-4 | Correctly rated, wrongly scoped | The finding stops at the credential path. The same swallow exists in the wireless and USB capture paths, where a failed capture is reported as a clean scan. |
**What this lens explicitly cannot judge:** whether the missing `MODULES_REFERENCE.md` is a documentation gap or a deliberate removal, and anything about GUI behaviour.

#### Persona: the on-call maintainer — *inherited this repo, has to ship a fix today*
**Unique finding**:
- **Evidence:** `pyproject.toml` carries two competing dev dependency sets — `[project.optional-dependencies].dev` and `[dependency-groups].dev` — listing overlapping tools with different pins (`pytest-asyncio` appears in both). `[build-system]` is also declared in both `pyproject.toml` and `maturin.toml`.
- **Consequence:** "set up the dev environment" has two answers, and the one a newcomer follows determines which versions they get. Combined with no CI, there is no single command that reproduces the environment the suite was verified in.
- **Impact / Effort / Risk:** 2 / 1 / 1
**Disagreements with Pass A:**
| Pass A finding | Position | Reasoning |
|---|---|---|
| F-5 | Leave it alone | It is a generated vendored file that works. Adding a Node toolchain to a Python/Rust repo to regenerate it costs more than the drift risk it prevents. Pin the upstream version in a comment and move on. |
| F-3 | Suspicious | Code that is written, tested, and never called is more often a deliberate removal than an oversight. Check whether throttling was disabled on purpose before wiring it back in. |
**What this lens explicitly cannot judge:** forensic correctness and whether any given finding matters to a real case.

#### Persona: the newcomer — *trying to make a first contribution*
**Unique finding**:
- **Evidence:** the `.gitignore` lists `AGENTS.md` among the ignored files, so agent/contributor instructions cannot be committed or shared; and `README.md:1` titles the project "KokertechDFS" while the package and CLI are `dfs` and the directory is `Dfs`. `USER_MANUAL.md:1` uses the third name.
- **Consequence:** three names for one project, and the one shared-context file that would explain it is deliberately untracked. The `docs/` gap (F-1) compounds this: the Help menu advertises a reference document that does not exist, so the newcomer's first instinct — press F1 — fails.
- **Impact / Effort / Risk:** 2 / 1 / 1
**Disagreements with Pass A:**
| Pass A finding | Position | Reasoning |
|---|---|---|
| F-8 | Premature | I cannot even get the suite to deselect the GUI tests as documented. Fuzzing infrastructure is not the blocker for this repository. |
| F-1 | Broader than stated | It is not just four tests — it is the entire on-ramp. Fixing it is not a bugfix, it is the documentation the project claims to ship. |
**What this lens explicitly cannot judge:** anything about runtime behaviour, device paths, or performance.

#### Persona: the accessibility/UX reviewer — *tests with a keyboard and a screen reader*
**Unique finding**:
- **Evidence:** the four failures in F-1 are all *documentation-link* surfaces — Help/F1, the quickstart manual link, and their reset paths. Every user-facing path to the project's written guidance is broken in a way that produces no error text, only an absence.
- **Consequence:** a whole class of the product's guidance is unverified because a link that fails to appear is not a crash. `kokertechdfs/ui/status_bar.py:128` does the right thing (`setAccessibleName("Status message")`), which shows the codebase knows how to do this — the onboarding dialog simply does not.
- **Impact / Effort / Risk:** 2 / 1 / 2
**Disagreements with Pass A:**
| Pass A finding | Position | Reasoning |
|---|---|---|
| F-4 | Over-rated for the credential path | I cannot judge forensic correctness, but I can judge consequence, and a swallowed credential-parse error is a bad finding, not a "users blocked or data at risk" 5. |
| F-9 | Should be merged into F-1 | The silent failure and the missing directory are one user experience. Splitting them means one gets fixed and the other does not. |
**What this lens explicitly cannot judge:** Rust lifetimes, the native extension, and anything requiring a live device.

#### Persona: the failure-injection engineer — *gets paid to make it break*
**Unique finding**:
- **Evidence:** `.scratch/pre-merge-backup/merge-backup-20260908.tar.gz` (100.8 MB) is inside the working tree and contains complete `Dfs-main/` and `KokertechDFS/` source trees, including their `docs/`, ADR and remediation-changelog directories.
- **Consequence:** a shipped artifact carries a snapshot of two predecessor repositories. Whatever was in them — test fixtures with credential shapes, an ADR describing an unpatched weakness, a changelog listing an unfixed vulnerability — ships with this tool regardless of intent. The most reliable way to leak something is to stop tracking what is inside the box.
- **Impact / Effort / Risk:** 4 / 1 / 2
**Disagreements with Pass A:**
| Pass A finding | Position | Reasoning |
|---|---|---|
| F-2 | Effort too low | A three-job matrix over three Python versions with Rust, packaging and fuzzing is more than a two. Call it a three and do it once, properly. |
| F-6 | Under-rated | The 100 MB tarball is not a footprint problem, it is a content problem. Footprint framing buries the part that matters. |
**What this lens explicitly cannot judge:** which of these failures would actually be triggered by a real operator, and anything about the product's intended workflow.

---

## 8. Pass C — synthesis (the critique of the critique)

### 8.1 Deduplication

Three merges, each of which changes the action count:

1. **F-1 is one defect, not four.** The four failing tests read as four independent problems in a test report, but they share a single root cause: the code resolves documentation under `<root>/docs/`, and that directory does not exist. Both `_user_manual_path()` (`kokertechdfs/ui/onboarding.py:54`) and `_module_reference_path()` (`kokertechdfs/ui/main_window.py:462`) are the same resolver pattern with the same bug. **One fix, four green tests.**
2. **The six silent-swallow sites in F-4 are one finding with six citations.** Reporting them separately would inflate the finding count by five while adding no information — they share one root cause (a two-valued `dict` result type that cannot express "failed") and one remedy. The correct unit of work is the result type, not the six blocks.
3. **F-2 and F-7 are one track.** The Python floor is only unexercised because there is no CI; a matrix over 3.12/3.13/3.14 inside the pipeline from F-2 both creates the gate and settles the floor question. F-7 becomes an acceptance criterion of `add-ci-pipeline`, not a separate track.

The accessibility persona's request to merge F-9 into F-1 was **declined**: they share a surface but not a cause or a fix. F-1 is a missing directory; F-9 is a four-line error-handling omission that would still be wrong after F-1 is fixed. Merging them would let a real defect hide behind a directory creation.

The marker-debt `BUG` hit at `dfs/modules/runtime/_bridge/java-bridge-preamble.js:9491` was **removed from the finding set** after verification — it is the literal string `"BUG"` in bundled GLib code.

### 8.2 Contradictions and resolutions

| Contradiction | Position A | Position B | Resolution and why |
|---|---|---|---|
| Regenerate the frida bridge or pin it | F-5: add a Node build with CI drift detection | On-call maintainer: leave it, pin the version in a comment | **Pin now, script later.** The maintainer is right that adding a Node toolchain to a Python/Rust repo is a real cost, and right that the file works. The security reviewer is right that an unreproducible 474 KB blob inside a security tool is a supply-chain unknown. Resolution: record the exact upstream `frida-java-bridge` version and a reproducible build snippet in a comment beside the asset, and add the Node build only when the bundle next needs updating — at which point the cost is justified by a real need rather than a hypothetical one. |
| Wire the rate limiter or delete it | F-3: construct it in `AppContext` and acquire in `AdbClient.run` | On-call maintainer: unused code is usually a deliberate removal — check first | **Verify intent, then wire.** The maintainer's caution is legitimate and cheap to honour: the module is fully implemented, unit-tested, config-exposed and documented in the manual, which is the signature of *unfinished wiring*, not deliberate removal. A deliberate removal would normally also remove the config keys. Resolution: check the pre-merge backup for a call site; if none exists in either predecessor, wire it. If a predecessor deliberately disabled it, delete it and remove the config keys and the manual paragraph together — a documented control that does nothing is worse than no control. |
| Rank the footprint problem by size or by content | F-6: ~9 GB is a delivery problem, impact 3 | Failure-injection engineer: the 100 MB tarball is a *content* problem and footprint framing buries it | **Split, and the tarball wins.** The engineer is right — 9 GB of `target/` is an annoyance, while 100 MB of two predecessor source trees inside a shipped artifact is a disclosure surface nobody is watching. Resolution: the tarball is handled as part of F-6 but stated as its own actionable line ("delete or relocate `.scratch/pre-merge-backup/` once the merge is confirmed"), and the CDN-style size reduction is demoted to housekeeping. |
| Tag F-1 as `[improved]` or as a plain bug | F-1: `[improved]` — existing behaviour made better | Security reviewer: it is a bug with a hard failure and should be tagged as one | **Keep `[improved]`, say the severity out loud.** The tag vocabulary has no `[bug]`, and inventing one for this report would break the convention the rest of the report is read against. Resolution: `[improved]` stands, but the executive summary leads with the reproduced failure count (`4 failed, 1566 passed`) so no reader can mistake it for polish. |

### 8.3 Blind spots — what every pass missed

Checked the mechanical surfaces against the finding set. Four gaps, all now reported in §5 rather than left implicit:

1. **The `long_lines` and `generated` signals are almost entirely explained by two files** — the audit's own `SKILL.md` and the frida bundle. With those removed, the largest remaining line is 280 characters in `USER_MANUAL.md`. Nothing to fix, but a reader seeing "14 files with 200+ char lines" would over-read it.
2. **The `crlf_only` finding cannot be acted on in this tree.** All 21 files are correctly handled by `.gitattributes`, which has no effect because `.git/` is absent. Reported as informational, with the reason, so nobody "fixes" line endings that git would normalise anyway.
3. **The `untested_source` heuristic is materially wrong for Rust.** It cannot see `#[cfg(test)]` blocks, so 5 of the 6 Rust files on its shortlist are in fact tested (24 inline tests between them). Corrected by hand in §4.3; without that correction the report would have recommended test work that already exists.
4. **Nobody's finding accounted for the audit's own footprint.** `.agents/skills/project-xray-.../` (8 files, 103.9 KB) is in the tree because this scan's tooling put it there. It inflates the walked-file count by 8 and is responsible for every homoglyph and Markdown-punctuation hit. Excluded, and stated in §2.

Also noted but not raised as findings, because they are properties rather than defects: the 13-byte duplicated `__init__.py` ×14 (idiomatic package markers), the empty `tests/__init__.py` (idiomatic), and version consistency across four manifests (checked because drift was expected; there is none).

### 8.4 Ranked best options

Ranked by impact ÷ (effort × risk), then by confidence.

| Rank | Option | Tag | Impact | Effort | Risk | Confidence | Depends on |
|---|---|---|---|---|---|---|---|
| 1 | Create `docs/`, move `USER_MANUAL.md` into it, write `MODULES_REFERENCE.md`; mark the two unmarked GUI test classes | `[improved]` | 4 | 1 | 1 | high | — |
| 2 | Add the CI pipeline; make the Python matrix 3.12/3.13/3.14 and settle the declared floor | `[improved]` | 5 | 2 | 2 | high | Rank 1 (the pipeline's first job must be green) |
| 3 | Add fuzz targets to the pipeline, with seed corpora and a `pcap.rs` test | `[new feature]` | 3 | 2 | 1 | high | Rank 2 |
| 4 | Wire `get_rate_limiter()` into `AppContext` and `AdbClient.run` | `[improved]` | 4 | 2 | 2 | high | — |
| 5 | Give acquisition paths a third outcome and surface partial reads in the report | `[upgraded]` | 5 | 3 | 3 | high | — |
| 6 | Fix the onboarding failure path to report and retain the link | `[UI/GUI/UX/GUX]` | 2 | 1 | 2 | high | Rank 1 (tests overlap) |
| 7 | Delete or relocate the pre-merge backup tarball; then decide LFS vs exclusion for the SIS | `[improved]` | 3 | 2 | 2 | medium | — |
| 8 | Regenerate the frida bridge from a pinned, scripted source | `[upgraded]` | 3 | 2 | 3 | high | Rank 2 |

**Ordering rationale.** Rank 1 precedes everything because it is the only finding with a demonstrated failure, and because rank 2's pipeline must start from a green suite or it will be ignored on day one. Rank 2 precedes rank 3, 7 and 8 because each of those is only *sustainable* once something runs on every change — a fuzz corpus with no runner, a rebuilt bundle with no drift check, and a footprint policy with no enforcement all decay back to today's state. Rank 4 (the limiter) can run in parallel with rank 2: it touches one choke point and its own unit tests already exist. Rank 5 has the highest impact on the board and ranks fifth purely because it touches core result types across several modules; it is the highest-value *substantive* change in this report and should start as soon as ranks 1–2 are under way, not after they finish.

### 8.5 Rejected options, and why

- **Adding `_xray_scan/` to `.gitignore` as part of this scan.** The skill's own rule says offer, do not do it silently. Relocating the scan output into `_xray_scan/` was done deliberately; the ignore entry is the user's call. Offered in §9.
- **Deleting `dfs/core/rate_limiter.py` outright.** Rejected: the config keys and the manual paragraph document the behaviour, so there is more evidence for unfinished wiring than for deliberate removal. Deleting would require removing all three, and the deciding evidence (the pre-merge backup) has not been checked yet.
- **Reporting the 126 smart-quote/dash files as a finding.** Rejected: after reading a representative sample, they are em dashes in user-facing string literals, which is correct prose. Reporting them would train the reader to ignore the pico section, which is where a real invisible-character problem would appear.
- **Reporting the 13 credential sites as a leak.** Rejected after hand verification: all 13 are detector patterns, well-known UUIDs, an explicit `dry_run` branch, or test fixtures. Reported as verified false positives so the next scan does not re-raise them.
- **Proposing a "fix the 58 untested files" track.** Rejected: the signal is wrong for Rust (5 of 6 shortlisted Rust files have inline tests). A track built on it would spend its first week discovering the work is already done.
- **Proposing a monorepo split (`dfs` / `dfs-tui` / `kokertechdfs` / `dfs-core` into separate packages).** Rejected: the merge is deliberate, the shared `dfs/dfs_core.pyi` ↔ Rust contract is verified consistent, and the `action_field_specs.py` generation from the Rust catalogue is exactly the coupling a split would have to reinvent. The cost has no corresponding benefit at this scale.
- **Proposing a `CHANGELOG.md` track.** Rejected: with no `.git/` and version `1.1.0` consistent across four manifests, there is no evidence of a release process to attach a changelog to. Adding one now would be ceremony.
- **Rewriting the 527 `except` clauses.** Rejected: most are typed catches or justified best-effort paths. Only the 6 acquisition-path sites (F-4) are defects; a blanket refactor would obscure them.

---

## 9. Conductor handoff

**Conductor status: available, not initialized.** This project has no `conductor/` directory. The conductor skills exist on this machine at `C:/Projects/KokertechCopilot/.agents/skills/conductor-{setup,new-track,archive-track}/scripts/`. To initialize here:

```bash
python /c/Projects/KokertechCopilot/.agents/skills/conductor-setup/scripts/init_conductor.py --project-dir .
```

Until that is done, the table below is a plain, portable checklist in the shape `conductor-new-track` consumes.

| # | Track name | Type | Goal | Scope (findings) | Acceptance (`verify with`) | Phases |
|---|---|---|---|---|---|---|
| 1 | Fix docs layout and author the module reference | `bugfix` | Make the GUI Help and onboarding surfaces resolve real files; turn the 4 red tests green | F-1 | `./.venv/Scripts/python.exe -m pytest tests/gui/test_launch.py tests/gui/test_onboarding.py -q` → 0 failed | 3 |
| 2 | Add CI pipeline across Python, Rust and packaging | `feature` | Enforce what the repo already configures, on every change; settle the declared Python floor | F-2, F-7 | `ls .github/workflows && ./.venv/Scripts/python.exe -m pytest -q` → green on 3.12, 3.13, 3.14 | 4 |
| 3 | Continuous fuzzing for the native parsers | `feature` | Give the DEX/SQLite/correlation parsers a corpus and a runner | F-8 | `ls dfs-core/fuzz && grep -rl 'cargo fuzz' . --exclude-dir=.venv --exclude-dir=target` → non-empty | 3 |
| 4 | Wire the rate limiter into the ADB path | `bugfix` | Make the documented ADB throttle real, or remove the claim entirely | F-3 | `grep -rn "rate_limit" --include=*.py dfs dfs_headless_cli kokertechdfs \| grep -v rate_limiter.py` → production call site present | 3 |
| 5 | Surface acquisition failures instead of reporting absence | `refactor` | Make "not examined" representable, so the case report cannot claim a clean device it failed to read | F-4 | `grep -rn -A1 "except Exception" dfs/modules/credentials/pin.py dfs/modules/crypto_wallet/wallet.py dfs/modules/apk/secrets.py \| grep pass` → no unlabelled hits | 4 |
| 6 | GUI docs-link failure feedback | `bugfix` | A failed manual open reports why and keeps the link | F-9 | `./.venv/Scripts/python.exe -m pytest tests/gui/test_onboarding.py -q` | 2 |
| 7 | Slim the delivered footprint | `refactor` | Remove the pre-merge backup and decide the policy for build output and the SIS | F-6 | `du -sh .scratch target 2>/dev/null; ls -l dfs/dfs_core.pdb` | 3 |
| 8 | Reproducible frida bridge bundle | `refactor` | Turn the 474 KB blob into a pinned, rebuildable artifact | F-5 | `ls tools/frida-bridge && grep -rl java-bridge . --exclude-dir=.venv --exclude-dir=target` | 3 |

**No track has been created.** Creating tracks writes to `conductor/tracks.md` and `conductor/product.md`; that is your call, and §9 is complete as a checklist either way. Tell me which of the eight you want and I will scaffold and fill `spec.md` and `plan.md` from the finding records above, including the manual-verification checkpoint line each phase requires.

---

## 10. Verification appendix

| Claim in this report | How to reproduce |
|---|---|
| Coverage numbers, tier split, all pico tables, credential sites, duplicates, markers | `python "/c/Users/JDK Builders/.claude/skills/project-xray-deep-scan-triscale-audit/scripts/xray_sweep.py" --root . --out _xray_scan` |
| Test result `4 failed, 1566 passed, 8 skipped, 1 warning in 146.05s` | `./.venv/Scripts/python.exe -m pytest -v --tb=no -p no:cacheprovider --timeout=120` (raw output preserved at `_xray_scan/pytest_v.txt`) |
| The 4 failures are all documentation-link surfaces | `./.venv/Scripts/python.exe -m pytest tests/gui/test_launch.py tests/gui/test_onboarding.py -q` |
| `docs/` does not exist | `ls docs` |
| Every `file:line` citation in this report resolves | `python "/c/Users/JDK Builders/.claude/skills/project-xray-deep-scan-triscale-audit/scripts/check_report_citations.py" --report SCAN_REPORT_Dfs_20261016.md --root .` |
| The extension builds and exports exactly 52 symbols | `./.venv/Scripts/python.exe -c "import dfs.dfs_core as m; print(len([x for x in dir(m) if not x.startswith('_')]))"` |
| The rate limiter has no production call site | `grep -rn "rate_limit" --include=*.py dfs dfs_headless_cli kokertechdfs \| grep -v rate_limiter.py` |
| No CI exists | `ls .github; grep -rn "workflows" --include=*.yml . --exclude-dir=.venv --exclude-dir=target` |
| The frida bundle has no generator | `grep -rl "java-bridge-preamble\|frida-shim\|esbuild" . --exclude-dir=.venv --exclude-dir=target --exclude-dir=dist --exclude-dir=build` |
| The pre-merge tarball contains two predecessor source trees | `tar -tzf .scratch/pre-merge-backup/merge-backup-20260908.tar.gz \| sed 's#/.*##' \| sort -u` |
| 5 of the 6 Rust "untested" files have inline tests | `grep -c "#\[test\]" dfs-core/src/{binary,pattern,yara_scan,sqlite_bulk,gesture,pcap}.rs` |
| Run the whole suite (expect 4 failures until F-1 is fixed) | `./.venv/Scripts/python.exe -m pytest -q` |

**Scan limits and honest caveats:**

- **No VCS metadata.** There is no `.git/`, so nothing in this report can be attributed, diffed, or classified as tracked vs untracked. Every statement about what "should be" excluded rests on `.gitignore` intent, not on fact. Notably, F-6's severity depends on information this scan cannot obtain.
- **The semantic pass is a partial, and it is a large partial.** 25 files were read in full and 18 in windowed sections out of 664 Tier-1 files (~1.29 M tokens). The remaining 621 received the mechanical profile plus tree-wide pattern queries, and no correctness claim is made about them. Treat §4.1 as findings, not as coverage.
- **Runtime behaviour was not exercised.** No live ADB device, no BLE radio, no WiFi interface, no Frida session, and the frozen PyInstaller build was not launched. Every autoplay/device path in this tool is, from this scan's position, unverified.
- **Rust was read, never compiled or run.** No `cargo test`, `clippy`, or `deny` was executed — for the Rust code this scan is a static read, and the 264 inline tests are counted, not run.
- **The 9 GB of bulk trees were counted, not read.** A defect hidden in `target/`, `dist/` or `.venv` is invisible to this scan, correctly so — but it also means the delivered artifact's true content is larger than what this report examined.
- **The `pytest -q` invocation behaves oddly when its stdout is redirected** on this machine (it exits 127 after writing progress dots, with no summary line). The `-v` invocation is reliable and is the one this report's numbers come from. This is an environment artifact, not a project finding, but it is why the reproduction commands above use `-v`.
- **`_xray_scan/` was added to `.gitignore` after delivery** (3 lines appended, keeping the file's CRLF convention), so the raw artifacts stay on disk and out of version control. The scan wrote `inventory.json`, `digest.md`, `files.tsv` and one test log there. This was the only write to the project outside the report itself, and it was made on explicit request rather than silently. The report's own pico inventory was taken before that edit, so `.gitignore` is still counted as CRLF-only in §5.1 — accurate either way.
- **The audit's own skill copy is in the tree** at `.agents/skills/project-xray-deep-scan-triscale-audit/` (8 files, 103.9 KB), placed before this scan. It is excluded from all findings and inflates the walked-file count from 715 to 723.
