# Improvement Report — Dfs (KokertechDFS), whole repository

**Scope:** the tracked tree at `5b0b64d` — 2,643 files scanned (469 source, 296 tests), 129,092 source lines. All of `dfs/` (243 files), `dfs_headless_cli/` (64), `kokertechdfs/` (58), `dfs-tui/` (Rust), `dfs-core/` (Rust), `scripts/` (7), `packaging/` (2), plus `docs/USER_MANUAL.md` and `README.md`. 89 findings, under the 100 you asked for as the cap.

**Not examined:** `dfs/modules/runtime/_bridge/java-bridge-preamble.js` (generated — its build recipe, not its code, is the subject); `dfs/modules/forensics/` beyond call sites, because F-1…F-6 and eight open tracks already own that package; `dfs-core/fuzz/corpus/` and the fuzz targets (noted only as untested); `dist/` binaries; `conductor/archive/` prose; `.github/workflows/ci.yml` beyond the version question; and every device, network and GPU path. Nothing was run against a device, and the only execution in this pass is the two-feed probe in ENHANCE-1.

**Read:** `AGENTS.md`, `conductor/tool_use_rules.md`, `conductor/workflow.md`, `docs/USER_MANUAL.md` (cmdlet table and forensics chapters), `docs/MODULES_REFERENCE.md`, `README.md`, `CHANGELOG.md` (Unreleased), `conductor/tracks.md` and all fifteen open track directories, `conductor/archive/` name index, `SCAN_REPORT_Dfs_20261031.md`, and the source files cited below. Nine delegated read passes (six package slices, then network+APK, credentials+exploitation+reporting, and a docs-versus-code pass); I then printed every cited line from disk and read the surrounding function wherever the claim depended on control flow.

## 1. What this is, as read

A forensic acquisition and analysis engine that runs entirely offline: a Python engine (`dfs/`), a Rust extension (`dfs-core/`, pyo3), a Rust TUI (`dfs-tui/`), a PySide6 desktop app (`kokertechdfs/`) and a Click CLI (`dfs_headless_cli/`), with a PowerShell wrapper and a PyInstaller bundle. Work flows from a device action, through an `AppContext` that owns a `CaseStore` (SQLite, hash-chained events) and an `_case_artifacts` manifest, into a report context that renders three HTML templates.

The code is unusually disciplined about the thing it says it is disciplined about: "a failure must not read as absence". `acquisition.py`, `recovery.py`, `pin.py` and `results.py` all carry comments explaining exactly which earlier bug the code prevents. The problems below are where that discipline stops at a package boundary — the extraction parsers, the APK and network modules, the reporting context, the PowerShell wrapper and the GUI have not had the same pass, so the oldest defect shape in this repo (failure published as empty) is now concentrated in the places the earlier sweeps did not reach.

The other structural fact: the same capability now has up to four surfaces (engine, CLI, TUI callback, GUI), and each carries its own copy of the summary/rendering logic. Four of the findings below are one surface silently missing a fix that landed in its siblings.

## 2. Do these first

| # | Item | Track | Impact | Effort | Risk | Conf. | Ratio |
|---|---|---|---|---|---|---|---|
| 1 | Cap the acquisition-failure list at a count the report states | Enhance | 4 | 1 | 1 | 5 | 20.0 |
| 2 | Rapid Triage dispatches two action ids no handler implements | Enhance | 4 | 1 | 1 | 4 | 16.0 |
| 3 | A `--sign` report exits 0 when it is not signed | Enhance | 4 | 1 | 1 | 4 | 16.0 |
| 4 | The PowerShell module's own fallback invocation cannot run | Extend | 3 | 1 | 1 | 5 | 15.0 |
| 5 | Feed sync locks every feed after the first out of the database | Enhance | 4 | 2 | 2 | 5 | 5.0 |

Items 1–4 are first because each is an hour of work that removes a lie from an artifact an examiner signs their name to. Item 5 scores 5.0 on the ratio — the fix is transactional — but it is the only defect in this report I reproduced, and a two-feed configuration silently syncs one feed.

**1. Cap the acquisition-failure list at a count the report states** — `collect_acquisition_failures` stops walking at 50 (`acquisition.py:49,171,206`) and `summarize_acquisition` publishes `failed_count: len(failures)` (`:231`). A case with 80 unreadable sources renders "partial: 50 sources unreadable". The product's central promise is that a partly-read case does not read as clean; here the count that proves it is the cap. Worse, the walk is a LIFO stack, so *which* 50 survive is arbitrary and a deep branch can crowd out a top-level failure. If nothing is done, every large partial case reports the same number and the number is always 50.

**2. Rapid Triage dispatches two action ids no handler implements** — stages 3 and 5 send `security.sweep` and `crypto.wallet` (`triage_wizard.py:83,97`). Neither id exists: `security.sweep` appears nowhere else in the tree, and the implemented wallet action is `crypto.wallets` (`_tui_callback_crypto.py:151`). So a wizard whose whole purpose is "run the five checks I trust" fails two of five every time, and the operator discovers it by watching it fail. A test that pins each `TRIAGE_STAGES` id against the registry is what stops the next rename from breaking it silently.

**3. A `--sign` report exits 0 when it is not signed** — `report.py:418-431` records `signature.get("status")` in the artifact metadata and does nothing else with it; `sign_report_file` returns `{"status": "unavailable", "reason": "gpg-not-found"}` when GPG is missing. The command prints the path and exits 0, so the unsigned document enters the exhibit list as a signed one. The fix is a branch and a non-zero exit.

**4. The PowerShell module's own fallback invocation cannot run** — `Dfs.psm1:71` returns the string `'python -m dfs'`, which `:101`, `:182` and `:437` then invoke as one executable. On the one host the fallback exists for — `dfs` not on PATH — every cmdlet throws, and `Get-DfsDevices` swallows it into `@()`, so a failed listing is indistinguishable from no device attached. The repo's own `test-completion.ps1` already does this correctly by splatting a token array.

**5. Feed sync locks every feed after the first out of the database** — `sync_ioc_feeds` opens one connection (`ioc_db.py:169`) and writes feed state through it after each feed (`:193`) without committing inside the loop; `add_iocs` (`:62-64`) opens a second connection per feed. The second feed's write waits five seconds and is recorded as `status: "error"`, `database is locked`. I reproduced it with two synthetic feeds: `feed-a updated 1`, `feed-b error 0 database is locked`. With the usual two-feed config, half the indicator set never lands, and the sync reports success.

## 3. Enhance — make what exists better

### ENHANCE-1 — Cap the failure list at a count you report, not at 50 you call the count

**Evidence:** `dfs/core/acquisition.py:49` `_MAX_FINDINGS = 50`; `:171` `while stack and len(failures) < limit:`; `:206` `return failures[:limit]`; `:231` `"failed_count": len(failures),`
**Symptom:** the walk stops after 50 recorded failures and the summary publishes that slice length as the case's failure count, printed by `dfs/modules/reporting/context.py` and both HTML templates. A deep LIFO branch can crowd out a top-level source.
**Change:** walk to completion counting, keep the first 50 for display, and return `failed_total` plus `failures_truncated`; render "showing 50 of 80".
**Why it matters:** the sentence that proves a case was partly read is the one sentence that must not be a cap.
**Scope:** `acquisition.py` (~15 lines), the caller in `reporting/context.py`, 2 tests.
**Scores:** Impact 4 (a partial case misstates its own severity) · Effort 1 (one module) · Risk 1 (additive fields) · Confidence 5 (read the walk and the summary).
**Verification:** a payload with 80 `acquisition_errors` → `failed_total == 80`, `failures_truncated is True`, summary says "80".

### ENHANCE-2 — Point Rapid Triage at actions that exist

**Evidence:** `kokertechdfs/ui/triage_wizard.py:83` `action_id="security.sweep",`; `:97` `action_id="crypto.wallet",`; `dfs_headless_cli/_tui_callback_crypto.py:151` `if action == "crypto.wallets":`
**Symptom:** two of five stages dispatch ids with no implementation, so every triage run reports failures for checks that never ran. `security.sweep` exists only in this file; `crypto.wallet` is the wrong id for the wallet scan.
**Change:** dispatch `crypto.wallets`; replace the app-sweep stage with a real action (`security.app-sweep` if it exists, otherwise the underlying attack-surface action) or drop the stage, and pin every stage id against the registry in a test.
**Why it matters:** the wizard is the bench workflow under time pressure; two fabricated steps undermine the three real ones.
**Scope:** 2 lines plus one registry test.
**Scores:** Impact 4 (a documented workflow is 60% functional) · Effort 1 (two ids and a test) · Risk 1 (UI-side) · Confidence 4 (grep across the tree; the callback's unsupported-action branch confirmed).
**Verification:** `pytest tests/gui` plus a test asserting each `TRIAGE_STAGES[i].action_id` is in `actions.registry`.

### ENHANCE-3 — Fail when a requested signature was not produced

**Evidence:** `dfs_headless_cli/report.py:418-419` `signature = (sign_report_file(output_path, key_id=gpg_key_id) if sign else {"status": "not-requested"})`; `:431` `"signature_status": signature.get("status"),`
**Symptom:** `report chain-of-custody --sign` and `report certify --sign` on a host without GPG write an unsigned document, register it with `signature_status: "unavailable"`, print the path and exit 0.
**Change:** branch on the status after signing; echo the reason to stderr and exit non-zero for `unavailable`/`error`, keeping the artifact registered so the trail shows what happened.
**Why it matters:** "signed" is a claim about admissibility, and the exit code is what a script believes.
**Scope:** `report.py` (~12 lines in two commands), `_tui_callback_report.py:337` for the TUI twin, 2 tests.
**Scores:** Impact 4 (an unsigned exhibit presented as signed) · Effort 1 (branch + exit) · Risk 1 (a refusal path) · Confidence 4 (read both commands and all four return branches of `sign_report_file`).
**Verification:** run `report certify --sign` with `gpg` removed from PATH → exit 1, stderr names `gpg-not-found`, artifact metadata still says `unavailable`.

### ENHANCE-4 — Emit correlation edges in a stable order

**Evidence:** `dfs-core/src/correlation.rs:112` `let mut edge_list = Vec::new();`; `:114` `for ((a, b), info) in edges.into_iter() {`
**Symptom:** `edges` is a `HashMap`; `edge_list` and the JSON built from it are reordered by Rust's randomised hasher on every run. Same inputs, different bytes — and this output is registered as an artifact and hashed, so two runs of one case can never match.
**Change:** sort the key set (`BTreeMap`, or `edge_list.sort_by(|a, b| (a.source, a.target).cmp(...))`) before serialising.
**Why it matters:** a reproducible engine that emits different evidence bytes per run is a verification problem, not a tidy-up.
**Scope:** one file, ~3 lines, one test comparing two runs byte for byte.
**Scores:** Impact 3 (breaks reproducibility of one artifact family) · Effort 1 (one sort) · Risk 1 (ordering only) · Confidence 5 (the other three collections in the function are already ordered).
**Verification:** `cargo test --offline` with a new test asserting identical JSON across two calls.

### ENHANCE-5 — Find the TUI config on Windows

**Evidence:** `dfs-tui/src/app/config.rs:406-412` `let home = std::env::var("HOME").ok()?;` (the only source tried)
**Symptom:** from a plain Windows shell `HOME` is unset, so `config_path()` returns `None`, `load_tui_config()` returns `None` and `save_tui_config()` silently returns — theme, prompt defaults and recent case directories never persist, with no message. `XDG_CONFIG_HOME` is ignored too.
**Change:** fall back `HOME` → `USERPROFILE` → `%APPDATA%`, and log once when no config directory resolves.
**Why it matters:** the TUI's whole memory of the examiner's setup is lost on the platform this product ships for.
**Scope:** one function, ~15 lines, one test that sets the env vars explicitly.
**Scores:** Impact 3 (settings silently do nothing on Windows) · Effort 1 (one function) · Risk 1 (additive fallback) · Confidence 5 (read the function and every caller goes through it).
**Verification:** launch the TUI on Windows, toggle the theme, restart — the theme is kept; `tui.toml` exists under `%APPDATA%`.

### ENHANCE-6 — Keep one copy of the case-integrity verdict for both surfaces

**Evidence:** `dfs_headless_cli/report.py:186-189` print `- External (outside the case)`, `- Audit trail`, `- Case record`; `dfs_headless_cli/_tui_callback_helpers.py:436-438` stops at `Unreadable`, `Unsupported`, `Custody chain` and uses `summary['...']` direct indexing.
**Symptom:** an examiner reading the integrity report from the TUI never sees that the audit trail is broken, that the case record is unverified, or that artifacts live outside the case — the three verdicts added by the archived `the_record_verdict_must_reach_every_surface` fix. A payload missing those keys raises a `KeyError` instead of printing.
**Change:** one renderer, called by both; `.get` semantics throughout.
**Why it matters:** the TUI is a supported surface, and this is the one report whose job is to say "the rest of this report can be trusted".
**Scope:** 2 files, ~15 lines, and a test that asserts all three lines in the TUI string.
**Scores:** Impact 3 (a verdict silently absent on one surface) · Effort 1 (copy six existing lines) · Risk 1 (string only) · Confidence 4 (read both functions).
**Verification:** the existing `tests/unit/test_record_verdict_surfaces.py` extended to the TUI renderer.

### ENHANCE-7 — Verify the sealed path, not a namesake beside the signature

**Evidence:** `dfs/core/custody.py:222-226` `target_path = pathlib.Path(local_path_str)` … `target_path = sig_path.parent / target_path.name`
**Symptom:** when the absolute path recorded in the seal no longer exists, verification silently switches to a file of the same name next to the `.sig`. Any file whose hash matches then passes, including a copy the examiner placed there, and the verdict says `verified` for a path the seal never named.
**Change:** verify only the recorded path, or return `verified-elsewhere` naming both paths so the substitution is visible.
**Why it matters:** the fallback exists to make verification convenient on a moved case; it also makes it possible to verify the wrong file.
**Scope:** `custody.py:218-232`, one test.
**Scores:** Impact 3 (a tamper check can pass on the wrong object) · Effort 1 (a branch) · Risk 1 (one path) · Confidence 4 (read the function end to end).
**Verification:** seal `/a/x.bin`, replace the original with a same-named file beside the sig → verdict is not `verified`.

### ENHANCE-8 — Reduce the serial to one filename component before the summary write

**Evidence:** `kokertechdfs/ui/triage_wizard.py:424` `out_file = case_dir / f"triage_summary_{self._serial}.json"`; the `OSError` branch at `:426-428` only logs a warning.
**Symptom:** an ADB-over-TCP serial is `host:port`, `:` is illegal in a Windows filename, `write_text` raises, and the run ends with "Failed to auto-save to case directory" — no summary and no registered artifact, while the UI says triage completed.
**Change:** pass the serial through `safe_record_name` (the engine already has it for exactly this) and surface a save failure as an error state.
**Why it matters:** triage over TCP is the normal path for a forensically acquired device.
**Scope:** 1 line plus the import; 1 test with `192.168.1.5:5555`.
**Scores:** Impact 3 (a whole triage run produces no evidence) · Effort 1 (one line) · Risk 1 (filename only) · Confidence 4 (read the write and the register call).
**Verification:** run `_write_summary` with a `host:port` serial into a temp case → file exists, artifact registered.

### ENHANCE-9 — Do not label a cleartext request `https://`

**Evidence:** `dfs/modules/network/_pcap_http.py:123` `return f"https://{host}{prefix}{path}"`; `dfs/modules/network/api_discovery.py:223` `if any(str(item.get("url") or "").startswith("http://") for item in http_requests):`
**Symptom:** a parsed request line (`GET /login HTTP/1.1` + `Host:`) is by definition cleartext, but `_request_url` fabricates an `https` scheme, so the stored `url`, `pattern` and `fingerprint` all claim TLS. Because every synthesised URL starts with `https`, the "cleartext HTTP requests were observed" review note can never fire for a real request line.
**Change:** keep the scheme unknown for a bare request line (`scheme_inferred: true`), and drive the cleartext note off that flag.
**Why it matters:** scheme is a finding in a network report — it is the difference between "the app encrypted this" and "the credentials crossed the wire".
**Scope:** `_pcap_http.py` ~10 lines, one note in `api_discovery.py`, 2 tests.
**Scores:** Impact 3 (evidence misstates the transport) · Effort 1 (one function) · Risk 1 (additive flag) · Confidence 4 (read both sites).
**Verification:** parse a capture with a plain `GET /login` → `url` has no `https://` prefix, `scheme_inferred is True`, review note present.

### ENHANCE-10 — Embed operator input with `json.dumps`, not quotes

**Evidence:** `dfs/modules/runtime/memory.py:38` `var pat = '{pat}'`; `:53` `send(JSON.stringify({{pattern: '{pattern}', …`; `:126` `Debug.dumpHprofData('{output_path}');`
**Symptom:** `--pattern "don't"` produces a `SyntaxError` in the generated script, and `memory_search` then reports `status: "warn"`, `timed_out: true`, `hit_count: 0` — a broken script is indistinguishable from a scan that ran out of time. A backslash silently changes the needle.
**Change:** interpolate with `json.dumps(value)` at all three sites.
**Why it matters:** the fix is three calls and it converts a silent wrong answer into a correct one.
**Scope:** 3 sites, 2 tests (`'` and `\` patterns).
**Scores:** Impact 3 (a valid search silently returns nothing) · Effort 1 (three calls) · Risk 1 (escaping only) · Confidence 4 (read the generated source).
**Verification:** a pattern containing `'` returns the same hits as the same pattern without it.

### ENHANCE-11 — Retry the Java preamble instead of latching its failure

**Evidence:** `dfs/modules/runtime/frida_manager.py:181-190` `if not _PREAMBLE_LOADED: _PREAMBLE_LOADED = True` … `except OSError: _PREAMBLE_CACHE = None`
**Symptom:** one transient `OSError` reading the asset latches `None` for the process lifetime, so every later script runs without the Java bridge and dies with `ReferenceError: Java is not defined` — exactly what the preamble exists to prevent — and the code path treats it as a partial checkout.
**Change:** leave `_PREAMBLE_LOADED` false on failure (or cache the failure separately with a retry), and record one warning.
**Why it matters:** a single failed read degrades every subsequent runtime session in that process.
**Scope:** 3 lines, one test with a patched `read_text`.
**Scores:** Impact 3 (all later sessions lose hooks) · Effort 1 (three lines) · Risk 1 (retry only) · Confidence 4 (read the block).
**Verification:** patch the first read to raise, run two sessions → the second includes the preamble.

### ENHANCE-12 — Give a failed triage export an error branch

**Evidence:** `kokertechdfs/ui/triage_wizard.py:468-470` `Path(save_path).write_text(...)` with no `try` and no user-facing branch.
**Symptom:** a read-only path, a locked file or a long path leaves the operator with no file and no message; the traceback goes to a console a frozen build does not have.
**Change:** catch `OSError` and report it in the log pane and status label, as `_write_summary` already does six lines above.
**Why it matters:** this is the button an examiner presses at the end of a triage run.
**Scope:** ~8 lines, 1 test.
**Scores:** Impact 3 (silent total loss of the run's output) · Effort 1 (a handler) · Risk 1 (error path) · Confidence 4 (read the function).
**Verification:** save to a read-only directory → status label shows the reason.

### ENHANCE-13 — Rank an app the analyser could not read above the clean ones

**Evidence:** `dfs/modules/security/app_sweep.py:206-208` `except Exception as exc: row["assessment_error"] = …; return row`; `:146` `score = int(row.get("risk_score") or 0)`
**Symptom:** a crashed assessment returns `risk_score` 0 and `blocked: False`, so it sorts to the bottom beside apps where nothing was found; the summary counts static-unavailable apps but not assessment failures.
**Change:** give `assessment_error` its own tier like `blocked`, and count it in `summary`.
**Why it matters:** "which app should I look at first" currently omits the one that broke the analyser.
**Scope:** ~10 lines, 1 test extending `test_scan_app_survives_assessment_failure`.
**Scores:** Impact 3 (the ranking hides its own blind spot) · Effort 1 (a tier) · Risk 1 (additive) · Confidence 4 (read both sites).
**Verification:** a sweep with one raising app → it ranks first, `apps_failed == 1`.

### ENHANCE-14 — Let the module search match actions, not just card labels

**Evidence:** `kokertechdfs/ui/main_window.py:437` `match = filter_text.lower() in card.module_label.lower()`
**Symptom:** typing `logcat`, `sqlite` or a module id gets "No modules match", although those actions exist inside cards whose labels never contain them.
**Change:** match module id, label, and action labels/ids.
**Why it matters:** the search box is the fastest path to a capability in a 100-action product, and it only knows 20 names.
**Scope:** `main_window.py` + `module_card.py`, ~15 lines, 1 test.
**Scores:** Impact 3 (routine navigation fails) · Effort 1 (one predicate) · Risk 1 (filter only) · Confidence 4 (read the filter branch).
**Verification:** typing an action name shows its card.

### ENHANCE-15 — Keep every script snapshot a reload produced

**Evidence:** `dfs/modules/runtime/_session_manager_shared.py:98` `filename = f"runtime_{session_id}_{_safe_name(label)}.js"` (no revision); `_session_manager_live.py:476` snapshots again on reload; `dfs/core/_case_artifacts.py:448` updates the existing row for that path.
**Symptom:** the bytes that produced the earlier events no longer exist in the case; a bundle export carries only the newest script, and the only trace is an `artifact.updated` event.
**Change:** include a reload counter or the source hash in the filename so each snapshot is its own artifact.
**Why it matters:** the script is the instrument that generated the events; replacing it breaks the link between evidence and method.
**Scope:** 2 lines plus the filename helper, 1 test over two reloads.
**Scores:** Impact 3 (evidence history overwritten in place) · Effort 1 (filename only) · Risk 1 (new files, no schema change) · Confidence 4 (read both paths).
**Verification:** load and reload one script → two artifacts, both `sha256`-verifiable.

### ENHANCE-16 — Report the module version from one place

**Evidence:** `scripts/Dfs.psd1:4` `ModuleVersion = '1.3.0'` against `pyproject.toml:7` `version = "1.4.0"`; `tests/unit/test_version_sync.py` asserts only `pyproject.toml`, `dfs-core/Cargo.toml` and `dfs/__init__.py`.
**Symptom:** `Get-Module Dfs` reports 1.3.0 for a 1.4.0 tree, and no gate can fail, so the drift recurs every release.
**Change:** extend `test_version_sync.py` to `scripts/Dfs.psd1`, `scripts/Dfs.psm1` and `kokertechdfs/__init__.py`; bump them.
**Why it matters:** `conductor/workflow.md` names the PowerShell files as part of the bump, so this is a documented step with no guard.
**Scope:** 1 test, ~15 lines; three one-line edits.
**Scores:** Impact 2 (wrong version reported to automation) · Effort 1 (test only) · Risk 1 (data edits) · Confidence 5 (read both files and the test).
**Verification:** the extended test fails before the bump and passes after.

### ENHANCE-17 — Make `doctor --strict` see the optional profile it prints

**Evidence:** `dfs/core/health.py:186` `full_ok = bool(core.get("ok") and all(...))`; `:188` `"ok": bool(core.get("ok"))`; `dfs_headless_cli/health.py:92` `if strict and not payload.get("ok"):`
**Symptom:** a host missing every optional extra prints `Full profile: INCOMPLETE` and `dfs doctor --strict` exits 0, so a provisioning check cannot use it as the gate it looks like.
**Change:** `--strict` gates on `ok` *and* `full_ok` (or add `--full-strict` and document which is which).
**Why it matters:** a guard that reports what it will not enforce is worse than no guard.
**Scope:** 2 files, ~6 lines, 1 test (`test_cli_health.py` already fakes `full_ok: false`).
**Scores:** Impact 2 (CI gate that never fails) · Effort 1 (one condition) · Risk 1 (exit code only) · Confidence 5 (read both).
**Verification:** the existing fixture with `full_ok: false` now exits non-zero.

### ENHANCE-18 — Write the custody signature atomically

**Evidence:** `dfs/core/custody.py:186` `sig_path.write_text(json.dumps(sig_data, indent=2), encoding="utf-8")`
**Symptom:** an interrupted seal leaves a truncated `.sig` over the previous one, and `verify_artifact_seal` then reports tampering although the evidence is intact.
**Change:** `write_json(sig_path, sig_data)` — `dfs/core/serialize.py` exists for this and its docstring argues the case.
**Scope:** one line plus the import, 1 test.
**Scores:** Impact 2 (a crash produces a false tamper verdict) · Effort 1 (one call) · Risk 1 (same bytes) · Confidence 5 (read both modules).
**Verification:** the existing seal tests pass; a truncated-write test leaves the old file intact.

### ENHANCE-19 — Stop inventing `WPA2-PSK` for a SoftAP config that states no security

**Evidence:** `dfs/modules/credentials/_wifi_parse.py:71` `return [(ssid, psk, security or "WPA2-PSK")]`
**Symptom:** `softap.conf` without `securitytype=` is reported as WPA2-PSK, so an open hotspot is recorded as encrypted and a WPA3 SAE hotspot as WPA2.
**Change:** return `security=None` and let the renderer say "unknown", matching `WifiCredential.security`'s existing `None`.
**Scope:** one line, one test.
**Scores:** Impact 2 (a security property invented in a credentials report) · Effort 1 (one line) · Risk 1 (a nullable field already exists) · Confidence 5 (read the function and the caller).
**Verification:** parse a `softap.conf` with no `securitytype` → `security is None`.

### ENHANCE-20 — Do not answer `oem_unlock_allowed` from the support property

**Evidence:** `dfs/modules/security/bootloader.py:26-27` `oem_unlock_allowed=props.get("sys.oem_unlock_allowed") or props.get("ro.oem_unlock_supported"),`
**Symptom:** when the device does not publish `sys.oem_unlock_allowed`, the field reports support — so a device that supports unlocking but has it disabled reads as `oem_unlock_allowed = 1`.
**Change:** leave `oem_unlock_allowed` `None` when the property is absent; support already has its own field.
**Scope:** 2 lines, 1 test.
**Scores:** Impact 2 (a lock-state claim inverted) · Effort 1 (two lines) · Risk 1 (a nullable field) · Confidence 5 (read the mapping).
**Verification:** props with only `ro.oem_unlock_supported="1"` → `oem_unlock_allowed is None`.

### ENHANCE-21 — Say when the wallet transaction list was cut at the limit

**Evidence:** `dfs/modules/crypto_wallet/wallet.py:544` `for tx in txrefs[: max(1, int(limit))]:`; `:556` `out.status = "ok" if out else "empty"`
**Symptom:** `limit=50` over 400 txrefs returns 50 rows and `status: "ok"`; the 350 omitted are invisible and the class carries no count to reveal them.
**Change:** carry `total`/`hidden_count` on `WalletTransactions` and render "showing 50 of 400".
**Scope:** ~10 lines plus the renderer, 1 test.
**Scores:** Impact 2 (a partial ledger reads complete) · Effort 1 (a field) · Risk 1 (additive) · Confidence 5 (read the slice).
**Verification:** 400-txref stub with `limit=50` → `len(out) == 50`, `out.total == 400`.

*From here the blocks keep every field of the template, compressed to one line each, so the backlog stays readable. Scores are unchanged.*

### ENHANCE-22 — Page the artifact query with a matched total
**Evidence:** `dfs/core/_case_artifacts.py:223` `matched = matched[:limit]`; `:229` `"artifact_count": len(matched),`
**Symptom:** `artifact_count` is the page size while `total_artifact_count` counts the whole manifest, so a filtered, limited query cannot say "50 of 300 matched" and a caller paging has no signal.
**Change:** add `total_matched` and `truncated`.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 5 — the two counts are both computed in the same return.

### ENHANCE-23 — Count requests and responses, not distinct patterns
**Evidence:** `dfs/modules/network/_pcap_http.py:37` `key = (method, host or "", path)`; `:72` `key = (status_code, reason)`
**Symptom:** 5,000 `GET /ping` calls report `request_count: 1`; a burst is indistinguishable from a single probe, and `api_discovery` inherits the number.
**Change:** carry `unique_*` beside `total_*`.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 4 — read both key builders; the field names promise volume.

### ENHANCE-24 — Report the 48-entry code-signal cap
**Evidence:** `dfs/modules/apk/_code_signals.py:235` `return sorted(names, key=score)[:48]`
**Symptom:** partial reads are reported (`truncated_entries`), skipped names are not; an APK with 400 candidates is scanned in 48 and `scanned_file_count: 48` carries no total, so an empty tracker list reads as "uses none".
**Change:** return `candidate_count`/`skipped_count` and make the cap a parameter.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 4 — read the slice and the stats payload.

### ENHANCE-25 — Round a sub-second capture window, or refuse it
**Evidence:** `dfs/modules/network/capture.py:61` `dur = int(duration_s)` (interpolated into the on-device `sleep {dur}`)
**Symptom:** `--duration 0.5` runs `sleep 0`, signals tcpdump immediately, and records a 0.5 s capture whose file holds only startup traffic.
**Change:** reject windows below one second or round up, and record the window actually used.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 4 — read the conversion and the recorded field.

### ENHANCE-26 — Do not count a certificate with no digest as a signer
**Evidence:** `dfs/modules/apk/_signing.py:97` `"sha256": hashlib.sha256(raw).hexdigest() if raw else None,`; `:22` `certificate_count = len(certificates)`
**Symptom:** when `cert.dump()` fails, the certificate still increments the count, appears in the lineage with a null hash, and keeps `_strict_signing_findings` out of its no-signing-visibility branch — provenance reported as visible with nothing to check.
**Change:** count only certificates with a digest and report the shortfall.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 3 — read the two sites; the finding branch was not traced.

### ENHANCE-27 — Enable P2P only when the command succeeded
**Evidence:** `dfs/modules/exploitation/wifi/p2p.py:147` `self._enable_p2p(interface)` (discarded); `:278-279` `self._p2p_enabled = True` / `return result.returncode == 0`
**Symptom:** a failing `wpa_cli p2p_set enabled 1` surfaces as "Failed to start P2P discovery", the operator debugs the wrong step, and `_p2p_enabled` stays `True`.
**Change:** check the boolean, fail with the enable error, set the flag only on exit 0.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 4 — read both methods.

### ENHANCE-28 — Keep the YARA backend's error
**Evidence:** `dfs/modules/security/malware.py:66-67` `except (LookupError, OSError, RuntimeError, TypeError, ValueError):` / `pass`
**Symptom:** a rule that fails to compile is discarded, and if `yara` is also absent the operator is told "run `maturin develop`" — sending them to rebuild a working extension.
**Change:** carry the first backend's exception into `MalwareScanError`.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 4 — read the handler; the message was read in `_require_backend`.

### ENHANCE-29 — Say when LOF did not run
**Evidence:** `dfs/modules/ai/anomaly.py:38-41` `except Exception: lof_raw = list(iforest_raw)`; `:63-65` `"models": {"isolation_forest": …, "local_outlier_factor": lof_scores[idx]}`
**Symptom:** when LOF cannot fit, its series is the IsolationForest series, both are normalised and averaged, and the per-model field still says `local_outlier_factor` — a two-model score is indistinguishable from a one-model score.
**Change:** set the field to `None` when LOF did not run and add `models_run`.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 5 — read the fallback and the payload.

### ENHANCE-30 — Report the predictions that were asked for and not produced
**Evidence:** `dfs/modules/ai/password_predictor.py:62` `while len(out) < count and attempts < count * 20:`
**Symptom:** a corpus that cannot fill the request returns quietly short (ask 500, get 120).
**Change:** return `requested`/`generated` and the reason.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 4 — read the loop.

### ENHANCE-31 — Record which IOC matcher ran
**Evidence:** `dfs/modules/intelligence/ioc.py:48` `matched_items = None`; `:53-54` `except Exception:` / `matched_items = None`
**Symptom:** any native `detect_iocs_native` failure silently switches to the regex matcher, which produces a different set; two hosts can return different indicators with no signal which engine ran.
**Change:** record `backend` and the native error on the run.
**Scores:** Impact 2 · Effort 2 · Risk 2 · Confidence 4 — read the fallback; the payload change reaches the report.

### ENHANCE-32 — Do not mint a confidence score for a payload with no stats
**Evidence:** `dfs/modules/intelligence/virustotal.py:137-139` `"confidence_score": min(100, int(round(detection_ratio * 100)) + (25 if detection_hits else 5))`
**Symptom:** an object with no `last_analysis_stats` reports `detection_ratio_text: "0/0"` and `confidence_score: 5` — a number where the answer was "no analysis".
**Change:** `analysis_available: false` and `confidence_score: None` when `engine_total == 0`.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 4 — read the whole function.

### ENHANCE-33 — Reject rate limits that cannot admit one operation
**Evidence:** `dfs/core/config.py:19-20` `rate_limit_per_device: int = Field(default=10, …)` (no validator); `dfs/core/rate_limiter.py:102-104` builds `TokenBucket(per_device_limit, per_device_limit)`
**Symptom:** `rate_limit_per_device = 0` builds a bucket that can never reach one token, so every adb call sleeps the 10 s timeout and raises — a one-character config typo makes the tool unusable with an error that blames rate limiting.
**Change:** a `field_validator` rejecting non-positive limits, with a named `ConfigError`.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 4 — read the model and the bucket construction.

### ENHANCE-34 — Publish one case schema version
**Evidence:** `dfs/core/_case_store.py:26` `STORE_SCHEMA_VERSION = 1`; `:930` `schema_version=4`; `:250` `raw.setdefault("schema_version", 2)`; `dfs/core/_case_common.py:136` `schema_version=4`
**Symptom:** the same case reports 4 from the store and 2 when migrated from `case_manifest.json`, while the store's own schema is published as 1 — any migration that branches on the field takes a different path depending on how it opened.
**Change:** one constant used by all four sites.
**Scores:** Impact 2 · Effort 1 · Risk 2 · Confidence 5 — all four lines read.

### ENHANCE-35 — Do not report a failed read as a wallet with no addresses
**Evidence:** `dfs/modules/crypto_wallet/wallet.py:274-276` `text, _error = _read_text_capped(path)` / `if not text: return []`
**Symptom:** over-ceiling or unreadable evidence yields an empty address list, printed as a result; `scan_file_for_crypto_artifacts` records the same error properly, so two entry points disagree about one file.
**Change:** return a result carrying `status`/`error` as `WalletLookup` already does.
**Scores:** Impact 3 · Effort 1 · Risk 2 · Confidence 5 — read both entry points; four callers use the signature.

### ENHANCE-36 — Open the case store read-only when the caller only reads
**Evidence:** `dfs/core/_case_store.py:299` `conn.execute("PRAGMA journal_mode=WAL")` in `_connect()`, used by `load_manifest`, `get_job` and `event_chain`
**Symptom:** `read_events` opens `mode=ro` so a bundle-imported case is verifiable, but every browsing read still sets a journal mode and needs write access, so on read-only media reads fail where verification succeeds. I could not confirm the failure without a read-only volume.
**Change:** a `readonly=True` connection that skips the pragmas.
**Scores:** Impact 2 · Effort 2 · Risk 2 · Confidence 3 — read the pragma and the callers; behaviour on read-only media untested.

### ENHANCE-37 — Make `cleanup_all` safe from a worker lane
**Evidence:** `dfs/core/cleanup.py:8-9` module-level `set` and `list` mutated without a lock; `cleanup_all` never clears the callback list.
**Symptom:** the GUI registers from worker lanes, so a concurrent `add` during `list(_temp_paths)` can be lost and a temp directory leaks; a callback from a closed session is replayed on the next `cleanup_all`, restoring that session's terminal state over the live one.
**Change:** a lock around both registries and clear the callbacks after running them.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 4 — read the module in full.

### ENHANCE-38 — Do not report "case switched" when nothing was persisted
**Evidence:** `kokertechdfs/ui/main_window.py:1319-1320` `if self._case_persistor is None:` / `return True`
**Symptom:** any host constructing `MainWindow()` without a persistor reports success and remembers nothing; the operator's case is gone next launch.
**Change:** return a distinct "not persisted" outcome.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 4 — read `_persist_case` and its callers.

### ENHANCE-39 — Carry the bootstrap error to the module grid
**Evidence:** `kokertechdfs/launcher.py:181` `log.error("Failed to load catalog or initialize engine: %s", exc)` → empty catalog; `ui/main_window.py:815` `self._status_bar.set_message(f"Loaded {public_count} modules", duration_ms=3000)`
**Symptom:** a missing native extension or broken install shows an empty grid and "Loaded 0 modules" for three seconds; in a frozen windowed build the log line has nowhere to go, and it looks exactly like a legitimately empty catalog.
**Change:** pass the exception to the window and show a persistent error state.
**Scores:** Impact 3 · Effort 2 · Risk 1 · Confidence 4 — read both ends.

### ENHANCE-40 — Show View Manifest after a case is created through the picker
**Evidence:** `kokertechdfs/ui/main_window.py:1229` `self._active_case = created_case` versus `:1289` `self._view_manifest_action.setEnabled(active_case is not None)` (only inside `_apply_active_case`)
**Symptom:** Create case → the status bar shows the case, but Ctrl+Shift+O stays greyed out until the operator re-selects a case, and `AppContext.case_id` is stale for any widget reading it.
**Change:** route both assignments through `_apply_active_case`.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 4 — read both blocks; no GUI test asserts the action state.

### ENHANCE-41 — Restore a corrupt manifest as an error, not as "no case"
**Evidence:** `kokertechdfs/case_persistence.py:83-85` `except Exception:` / `return None` after `load_case_manifest(case_dir)` (the docstring at `:65-67` documents the behaviour)
**Symptom:** a corrupt or half-written manifest means the next launch starts with no case, no message, and the engine log unanchored — the failure-reads-as-absence shape on the startup path, deliberately.
**Change:** keep `None` for the two explicitly stale conditions; surface a read error to the operator.
**Scores:** Impact 3 · Effort 2 · Risk 2 · Confidence 4 — read the function and its docstring; changing documented behaviour needs the docstring changed with it.

### ENHANCE-42 — Report an unreadable exhibit as unreadable, not unhashed
**Evidence:** `dfs/modules/reporting/chain_of_custody.py:311-320` `try: sha256 = sha256_file(path)[0]` / `except OSError: sha256 = None`
**Symptom:** an exhibit unreadable at report time renders like one that never had a hash — the distinction the custody log exists to preserve.
**Change:** record the `OSError` on the item and render it.
**Scores:** Impact 3 · Effort 1 · Risk 1 · Confidence 4 — read the block.

### ENHANCE-43 — Publish exploitation evidence with a rename and hash the file
**Evidence:** `dfs/modules/exploitation/results.py:248` `dest_path.write_bytes(data)`; `:260` `item.sha256 = hashlib.sha256(data).hexdigest()`
**Symptom:** a job killed mid-write leaves a short file at the exhibit path while the manifest records the hash of the in-memory buffer, so the next verification reports the evidence as modified.
**Change:** write `name.part`, `os.replace`, then hash the published file.
**Scores:** Impact 3 · Effort 1 · Risk 2 · Confidence 4 — read both lines; the `.part` convention already exists in the pull path.

### ENHANCE-44 — Write the authorisation export atomically and as UTF-8
**Evidence:** `dfs/modules/exploitation/authorization.py:482` `output_path.write_text(json.dumps(data, indent=2))`
**Symptom:** on Windows the locale codec raises `UnicodeEncodeError` for a non-cp1252 target name, so an engagement's authorisation record cannot be exported at all; an interrupted write truncates the previous one.
**Change:** `write_json(output_path, data)`.
**Scores:** Impact 3 · Effort 1 · Risk 1 · Confidence 5 — read the line and `dfs/core/serialize.py`.

### ENHANCE-45 — Do not drop a report section whose artifact cannot be loaded
**Evidence:** `dfs/modules/reporting/context.py:437-441` `if path.stat().st_size > _TRAFFIC_JSON_SIZE_LIMIT: return None` … `except Exception: return None`; `:624-625` the same in `_load_json_artifact`
**Symptom:** a corrupt, oversized or half-written network/APK JSON removes its whole section from both reports while the artifact still appears in the manifest — the report gets cleaner the more of it failed to load.
**Change:** return `(payload | None, error)` and render one "not loaded" line per artifact naming the reason.
**Scores:** Impact 4 · Effort 2 · Risk 2 · Confidence 4 — read both loaders.

### ENHANCE-46 — Do not let a failed runtime start leave the app suspended
**Evidence:** `dfs/modules/runtime/_session_manager_live.py:102` `script = manager.load_script(session, source, on_message=on_message)` (after `spawn_and_attach`, which leaves the process suspended by design — `frida_manager.py:98-110`); `:269` `except Exception as exc:` updates the record and re-raises
**Symptom:** a bad script or a transport drop freezes the target app on the device until someone kills it; the case records only "failed to start".
**Change:** detach and resume/kill the spawned pid in the failure branch, and record the pid left suspended if cleanup fails.
**Scores:** Impact 4 · Effort 2 · Risk 2 · Confidence 4 — read the start path and the failure branch end to end.

### ENHANCE-47 — Process APK manifests that fail to parse as failures
**Evidence:** `dfs/modules/apk/decompile.py:111-112` `except ParseError:` / `pass`; `dfs/modules/apk/_manifest_components.py:30` `except ParseError:` → empty inventory; `dfs/modules/apk/static_analysis.py:362` `if not info.get("permissions"):` emits "No runtime permissions declared"
**Symptom:** a manifest nothing could read produces a positive statement about it, and no field distinguishes it from an app that declares nothing.
**Change:** record `manifest_parse_error`, emit it as a finding/acquisition error, and suppress `no_permissions` when the manifest was unreadable.
**Scores:** Impact 4 · Effort 2 · Risk 2 · Confidence 4 — read all three sites; F-13 covers a different half of these findings (defaults).

### ENHANCE-48 — Score a MASVS checklist only over checks that ran
**Evidence:** `dfs/modules/security/owasp.py:368` `status = "fail" if matched else "pass"`; `:401` `overall_score = int(round((total_pass / total_checks) * 100)) if total_checks else 100`; `dfs/modules/security/_attack_surface_report.py:138` `mastg = mastg_summary({"findings": findings, "risk_summary": risk})`
**Symptom:** `pass` is derived from the absence of a finding id, and the scorecard is built even when the APK pull was blocked and no static analysis ran — a run that analysed nothing reports 100 over 14 checks.
**Change:** mark a check `not_assessed` when the analysis that would produce its finding did not run, and exclude it from the score.
**Scores:** Impact 4 · Effort 2 · Risk 2 · Confidence 4 — read the scorecard and the unconditional call.

### ENHANCE-49 — Raise from the extraction parsers instead of returning `[]`
**Evidence:** `dfs/modules/extraction/sms.py:63-64` `if cur is None:` / `return []`; the caller's `except sqlite3.Error` at `:138` and the `DeviceError` at `:143` are therefore unreachable for a parse failure; `dfs/modules/extraction/messaging.py:183` `if rows is None: return []` and `:239` `rows = None`
**Symptom:** a corrupt or unrecognised `mmssms.db` is reported as "no messages", the second database candidate is never tried, and the fallback ladder the code already contains never runs.
**Change:** raise the last `sqlite3.Error` (or return a status) so the fallback and the final error work as written.
**Scores:** Impact 4 · Effort 2 · Risk 2 · Confidence 4 — read the parsers and the ladder.

### ENHANCE-50 — Stop aborting the whole capture analysis at the packet cap
**Evidence:** `dfs-core/src/pcap.rs:637-642` `if packets.len() >= MAX_NATIVE_PACKETS { return Err(PyValueError::new_err("PCAP native packet limit exceeded")); }` (duplicated for pcapng at `:644-650`)
**Symptom:** 250,000 packets — a few minutes of busy traffic — makes the command fail entirely, so the examiner gets no protocols, ports or DNS at all and the work already done is thrown away.
**Change:** stop reading at the cap, return the analysis with `truncated: true` and `packets_read`.
**Scores:** Impact 4 · Effort 2 · Risk 2 · Confidence 5 — read both loops.

### ENHANCE-51 — Truncate the IOC sync rather than the database lock
**Evidence:** `dfs/modules/intelligence/ioc_db.py:169` `con = sqlite3.connect(str(path))`; `:192-193` `added = add_iocs(path, records)` / `_write_feed_state(con, …)`; `:62-64` `add_iocs` opens its own connection
**Symptom:** the outer connection's state write is not committed inside the loop, so the second feed's insert blocks on a RESERVED lock for 5 s and is recorded as `status: "error", "database is locked"`. Reproduced: `feed-a updated 1`, `feed-b error 0 database is locked`.
**Change:** one connection for the whole sync — pass it into `add_iocs` — and commit per feed.
**Scores:** Impact 4 · Effort 2 · Risk 2 · Confidence 5 — reproduced with two synthetic feeds.
**Verification:** two feeds returning one indicator each → both `updated`, two rows in `list_iocs`.

### ENHANCE-52 — Detect UTF-16 resources instead of reading them as nothing
**Evidence:** `dfs/modules/apk/secrets.py:261` `text = data.decode("utf-8", errors="ignore")`; `dfs/modules/apk/_code_signals.py:243` `raw.decode("utf-8", errors="ignore").splitlines()`
**Symptom:** Android resources are frequently UTF-16, so both scans read empty or single-glyph lines and record no error — indistinguishable from "this file held no secrets".
**Change:** detect the encoding (BOM / NUL interleaving) and fall back to UTF-16 when the UTF-8 result is empty but the bytes are not.
**Scores:** Impact 3 · Effort 2 · Risk 2 · Confidence 3 — patterns read at both sites; the frequency of UTF-16 in real APKs is not measured here.

### ENHANCE-53 — Report a truncated extraction at the fallback provider
**Evidence:** `dfs/modules/extraction/_provider_query.py:174` `if len(rows) >= limit:` / `break`
**Symptom:** on an unrooted device an inbox of 5,000 SMS yields exactly `limit` rows with nothing saying more existed; `_MAP_ROW_CAP` truncates the contact-ID maps the same way, so later contacts lose their names.
**Change:** probe `limit + 1` and return `truncated` / `total_known`.
**Scores:** Impact 3 · Effort 2 · Risk 1 · Confidence 4 — read the loop and the callers.

### ENHANCE-54 — Name the reason when no WiFi config could be read
**Evidence:** `dfs/modules/credentials/wifi.py:68-70` `except Exception:` / `log.debug(…)` / `continue`; `:97` `raise DeviceError("No supported WiFi config file found")`
**Symptom:** five candidates are tried, every pull/parse failure is a debug log, and a device where each pull failed for permission or I/O reasons gets the same sentence as a device with no config.
**Change:** carry the last failure into the raised `DeviceError`, keeping "found nothing" for a run where every pull succeeded and every file was empty.
**Scores:** Impact 3 · Effort 2 · Risk 1 · Confidence 4 — read the function in full.

### ENHANCE-55 — Treat a short passkey export as a failed artifact
**Evidence:** `dfs/modules/credentials/_passkey_exports.py:90-91` `if not p.is_file() or p.stat().st_size < 100:` / `return []`; `:101-102` header check → `return []`
**Symptom:** a partial pull (under 100 bytes, or a half-copied file) yields `[]` with no acquisition entry, unlike the `OSError` branch which does record — the artifact looks acquired and empty.
**Change:** call the function's own `record(...)` on both guards.
**Scores:** Impact 3 · Effort 1 · Risk 1 · Confidence 4 — read both returns and the recording helper.

### ENHANCE-56 — Do not mark a completed job `partial` on a nested boolean
**Evidence:** `dfs_headless_cli/_tui_callback_helpers.py:104-105` `for key in ("ok", "configured", "installed"): if payload.get(key) is False: return True` (recursive, `:107`); `:161` `status = "partial" if _payload_has_partial_signal(payload_data) else "succeeded"`
**Symptom:** any result that legitimately reports a nested `ok: false` — an empty provider, an unreadable artifact — turns a completed job into `partial` with an irrelevant recovery hint, so job history over-reports failure.
**Change:** decide partiality from the action's declared fields, not arbitrary nested keys.
**Scores:** Impact 3 · Effort 2 · Risk 2 · Confidence 4 — read the walk and its caller.

### ENHANCE-57 — Save the zeroclick payload atomically, with an encoding
**Evidence:** `dfs/modules/exploitation/zeroclick/payload.py:449-450` `with open(output_path, "w") as f:` / `json.dump(payload_dict, f, indent=2)`
**Symptom:** locale-dependent encoding on Windows, and an interrupted write leaves half a JSON document that `load_payload` cannot open.
**Change:** `write_json(Path(output_path), payload_dict)`.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 5 — read the block; the same handler as ENHANCE-44.

### ENHANCE-58 — Cap the pattern-scan match list and say it was capped
**Evidence:** `dfs-core/src/pattern.rs:131` `offsets[m.pattern().as_usize()].push(m.start());`
**Symptom:** `MAX_DATA_BYTES` is enforced but the match count is not; a one-byte literal over a large image pushes hundreds of millions of `usize` and serialises them into one JSON string.
**Change:** cap offsets per pattern and report `match_count` + `truncated`.
**Scores:** Impact 3 · Effort 2 · Risk 2 · Confidence 3 — read the push site; peak memory not measured.

### ENHANCE-59 — Return a parse error, not `None`, when a pcap record is cut short
**Evidence:** `dfs-core/src/pcap.rs:424` `if self.offset + incl_len > self.data.len() { return None; }`; `:539` the same in `PcapngReader`; `:637` `while let Some(pkt) = reader.next_packet()`
**Symptom:** `next_packet() -> Option` returns `None` at clean EOF and when a record runs past the end, so a capture cut mid-record is analysed as complete with a smaller packet count.
**Change:** `Result<Option<&[u8]>, ParseError>` plus `truncated`/`packet_count` in the output.
**Scores:** Impact 3 · Effort 2 · Risk 2 · Confidence 4 — read both readers; the existing tests assert `None` for the truncated case, so they encode the defect.

### ENHANCE-60 — Validate the pcapng section-header length before using it as an offset
**Evidence:** `dfs-core/src/pcap.rs:495-514` `let shb_len_bytes = &data[4..8];` … `offset: shb_len`
**Symptom:** a damaged SHB length (0, 4, or past EOF) makes the reader start inside or before the header; the first block then fails the `blen < 12` test and the file yields zero packets, reported as an empty capture.
**Change:** require `shb_len >= 28 && shb_len % 4 == 0 && shb_len <= data.len()`.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 4 — read `PcapngReader::new`.

### ENHANCE-61 — Do not turn an undecodable SQLite value into an empty string
**Evidence:** `dfs-core/src/sqlite_bulk.rs:83` `json!(v.as_i64().unwrap_or_default())`; `:85` `json!(v.as_str().unwrap_or("").to_string())`; `:86` `hex::encode(v.as_blob().unwrap_or(&[]))`
**Symptom:** non-UTF-8 `TEXT` exports as `""` with the row count unchanged, so an evidence row reads as present-but-empty with nothing recording that decoding failed.
**Change:** emit `null` plus a per-row `undecodable` list, and count affected rows.
**Scores:** Impact 3 · Effort 2 · Risk 1 · Confidence 4 — read the match arms.

### ENHANCE-62 — Close the runtime session even when detach fails
**Evidence:** `dfs/modules/runtime/_session_manager_live.py:577` `_close_live_session(live)` before the `status="stopped"` update at `:578-584`
**Symptom:** a raising `detach()` leaves the handle popped and the case still saying `active`; the session cannot be stopped again without reconnecting.
**Change:** update the record in a `finally`, and report a failed detach in `error_message`.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 4 — read the function.

### ENHANCE-63 — Keep the runtime message's binary payload
**Evidence:** `dfs/modules/runtime/_session_manager_live.py:67` `payload={"message": payload, "data_present": data is not None}`
**Symptom:** a script that does `send(obj, arrayBuffer)` — a memory slice, a dumped buffer — leaves a record saying data was present and no bytes anywhere in the case.
**Change:** write `data` into the session's derived area and record path and hash, or reject the message with a named error.
**Scores:** Impact 3 · Effort 2 · Risk 2 · Confidence 4 — read the handler; no other path claims the buffer.

### ENHANCE-64 — Register the heap dump, not its summary
**Evidence:** `dfs_headless_cli/runtime.py:372-390` registers only `output` (the JSON) as `runtime-heap-dump` with `metadata={"remote_output_path": output_path, …}`; `dfs/modules/runtime/memory.py:126` writes the hprof on the device
**Symptom:** the manifest gains a kilobyte-sized `runtime-heap-dump` artifact while the dump itself stays at `/sdcard/dfs.hprof`; if the device is reused, the case has no heap.
**Change:** pull the hprof through the bounded extraction path and register it as a child, or rename the artifact so it does not read as the dump.
**Scores:** Impact 3 · Effort 2 · Risk 2 · Confidence 4 — read both.

### ENHANCE-65 — Do not call a probe exception "the server is not running"
**Evidence:** `dfs/modules/runtime/booster.py:76-77` `except Exception:` / `return False` in `is_server_running`; `:87-89` `get_device_abi` falls back to `"android-arm64"` on any error; `dfs/modules/runtime/_session_manager_preflight.py:104-112` turns that into check `frida-server` = `fail`
**Symptom:** an adb hiccup blocks the session with the wrong diagnosis and offers remedial deployment for a device that may already be serving; `remediate` uses `is_server_running()` as its "already running" gate.
**Change:** a tri-state (running / absent / probe failed) with its own check status and hint.
**Scores:** Impact 3 · Effort 2 · Risk 1 · Confidence 4 — read both packages' sides.

### ENHANCE-66 — Bound the frida-server decompression
**Evidence:** `dfs/modules/runtime/booster.py:145` `decompressed = lzma.decompress(xz_data)`, with `_require_file_sha256` called after the write at `:149`
**Symptom:** the HTTP body is capped elsewhere, the expansion is not: a hostile or corrupt release response expands until the process dies, and the digest check that would reject it runs after the allocation.
**Change:** stream to a temp file with a byte budget, hash the output, delete on mismatch.
**Scores:** Impact 2 · Effort 2 · Risk 1 · Confidence 4 — read the download path.

### ENHANCE-67 — Let `analyze evidence` register its output in a case
**Evidence:** `dfs_headless_cli/analyze.py:26-49` has `--dir/--pattern/--output` and no `--case-dir`; the TUI twin registers with `category="analyze-evidence"`
**Symptom:** a CLI examiner analysing into a case gets an unregistered JSON file — the bundle will not carry it and the manifest will not hash it — while the same action in the TUI does.
**Change:** accept `--case-dir` and register the output.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 4 — read both commands.

### ENHANCE-68 — Do not accuse `--window-start` of an unrelated failure
**Evidence:** `dfs_headless_cli/report.py:497-499` `except (ValueError, ReportingError) as exc: raise click.BadParameter(str(exc), param_hint="--window-start")`
**Symptom:** any failure in `case_certification_report` — an unreadable case record, a bad manifest — is reported as `Invalid value for --window-start`, even when the flag was never passed.
**Change:** catch narrowly and name the real parameter, or re-raise as `ClickException`.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 4 — read the handler.

### ENHANCE-69 — One default limit per extraction, and reject zero
**Evidence:** `dfs_headless_cli/_extract_basic.py:60` `@click.option("--limit", type=int, default=500)`; `dfs_headless_cli/_tui_callback_extraction.py:22` `default_limit: int = 200`; `:32` `limit = int(params.get("limit") or default_limit)` (an explicit `0` becomes 200)
**Symptom:** the same unset parameter returns 200 rows in the TUI and 500 in the CLI, and a GUI `limit 0` silently extracts 200 while the CLI refuses it.
**Change:** one constant feeding the Click defaults and the generated field specs; treat `0` as invalid on both.
**Scores:** Impact 2 · Effort 2 · Risk 2 · Confidence 4 — read all four sites.

### ENHANCE-70 — Stop the TUI device refresh blocking the event loop
**Evidence:** `dfs-tui/src/app/async_dispatch.rs:14-18` `let result = bridge::call(&self.callback, "device.list", &params);`
**Symptom:** `adb devices` plus model probes runs on the draw/key thread, so input, the spinner and cancellation are frozen for its duration.
**Change:** route it through `spawn_async`; `apply_result` at `:243-300` already handles `device.list`.
**Scores:** Impact 3 · Effort 2 · Risk 2 · Confidence 5 — read both functions.

### ENHANCE-71 — Make cancel mean "stop", not "forget"
**Evidence:** `dfs-tui/src/app/async_dispatch.rs:82-90` `cancel_async` sends the token then clears the receiver and sets `busy = false`; `:163-180` `thread::spawn` checks the token only before and after `bridge::call`
**Symptom:** cancelling an acquisition frees the UI while the callback keeps running, and `busy = false` lets a second action start against the same case and serial.
**Change:** keep `busy` until the worker acknowledges, hand the token into the callback so it can abort between stages, and say "stop requested, still running".
**Scores:** Impact 4 · Effort 3 · Risk 3 · Confidence 4 — read the dispatch and cancel paths; the callback's cancellation surface was not examined.

### ENHANCE-72 — Preserve the bridge's error text when a field will not extract
**Evidence:** `dfs-tui/src/bridge.rs:48-90` each field via `if let Ok(s) = v.extract::<String>()`; `:22-27` `error_message()` → `unwrap_or_else(|| "Operation failed".to_string())`
**Symptom:** an `error` that is an exception object, `None` or truncated UTF-8 is dropped and the pane shows a generic failure, losing the engine's message.
**Change:** set `error` to `format!("unreadable {} field: {:?}", name, v)` when the field exists but will not extract.
**Scores:** Impact 2 · Effort 2 · Risk 1 · Confidence 4 — read `parse_result`.

### ENHANCE-73 — Do not discard and then overwrite a corrupt TUI config
**Evidence:** `dfs-tui/src/app/config.rs:431-432` `let data = std::fs::read_to_string(path).ok()?;` / `toml::from_str(&data).ok()`; `:435-440` `let _ = std::fs::write(path, data);`
**Symptom:** an unreadable or malformed `tui.toml` becomes "no config" with no warning, and the next theme toggle overwrites the recoverable original non-atomically.
**Change:** keep the file on a parse error (rename to `tui.toml.bad`, log), and write via temp file + rename.
**Scores:** Impact 2 · Effort 2 · Risk 1 · Confidence 5 — read all three functions.

### ENHANCE-74 — Walk IPv6 extension headers
**Evidence:** `dfs-core/src/pcap.rs:213` `let next_header = ip_data[6];` with branches only for `6` and `17` (`:232`, `:264`)
**Symptom:** a packet with a hop-by-hop, routing, fragment or destination-options header is counted as `ipv6` with no ports, so its TCP/UDP traffic disappears from `ports` and `connection_edges`.
**Change:** loop through extension headers (bounded) until a transport protocol is reached.
**Scores:** Impact 2 · Effort 3 · Risk 2 · Confidence 3 — read `parse_ipv6`; how common those headers are in captures is unknown here.

### ENHANCE-75 — Do not present text-mined SNI as handshake evidence
**Evidence:** `dfs/modules/network/_pcap_tls.py:7` `_TLS_SERVER_NAME = re.compile(` … `(?:server_name|sni|hostname)[:=\s]+(…)`
**Symptom:** a ClientHello carries the server name as length-prefixed bytes with no plaintext label, so `server_names` is empty for a capture full of TLS and fills only when text happened to print `sni=`; `api_discovery` then reports `tls_server_name_count: 0`, which reads as "no TLS hosts were contacted".
**Change:** parse extension 0 from the payload, or rename the field to `text_sni_hints` and say handshakes were not parsed.
**Scores:** Impact 3 · Effort 3 · Risk 2 · Confidence 4 — read the regex and the field; the wire format is standard.

### ENHANCE-76 — Report one malformed `.dex` without losing the others
**Evidence:** `dfs/modules/apk/_decompile_dex.py:22-23` `if name.endswith(".dex"):` … `parse_dex_header_json(dex)` inside the `namelist()` loop with no per-entry guard
**Symptom:** the first malformed entry raises out of `extract_dex_headers`, so a multi-dex APK reports no headers at all and discards the valid ones parsed before it.
**Change:** catch per entry, append `{"file": name, "error": …}`, keep the rest, report an error count.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 3 — read the loop; the exception type from `parse_dex_header_json` was not traced.

### ENHANCE-77 — Do not leave a half-populated decompile tree
**Evidence:** `dfs/modules/apk/decompile.py:124` writes `manifest.json` before the pipeline runs; `dfs/modules/apk/_decompile_tools.py:170-172` `result = run_process(command, timeout_s=600.0)` / `if result.return_code != 0:` / `raise ApkError(...)`
**Symptom:** a timed-out or failed `apktool`/`jadx` stage leaves `output_dir` populated with a partial tree and a `manifest.json`, with no `decompile_report.json` and nothing marking it partial.
**Change:** on a stage failure write the report with `status: "failed"`, `failed_stage` and the partial file count, or remove the tree.
**Scores:** Impact 2 · Effort 2 · Risk 2 · Confidence 3 — read both sites; whether a caller inventories the directory afterwards was not traced.

### ENHANCE-78 — Check the ADB bypass the auto-exploit vector owns
**Evidence:** `dfs/modules/exploitation/auto_exploit.py:205` `result = connector.connect(target, bypass_auth=False, dry_run=dry_run)`; `dfs/modules/exploitation/adb_tcp/connector.py:68` `bypass_auth: bool = False,`
**Symptom:** the auto-exploit vector is permanently run with the bypass disabled, so a device that only accepts an unauthorised connection is recorded as a failed vector, and the one caller that could exercise the capability never does.
**Change:** pass `bypass_auth=True` (or take it from the authorisation scope).
**Scores:** Impact 3 · Effort 1 · Risk 2 · Confidence 4 — read both; the authorisation gate is a separate track and is respected.

### ENHANCE-79 — Let a missing setting be a finding, not silence
**Evidence:** `dfs/modules/security/device_audit.py:125` `adb_enabled = _shell_best_effort(` (the helper returns `None` on failure, and every probe is `if <value>:` guarded)
**Symptom:** a timed-out `settings get` produces no finding at all, and an unparseable patch date is labelled `info` rather than unknown — the audit's silence is its "clean" signal.
**Change:** emit an `unreadable` finding per failed probe and label an unparseable patch date as unknown.
**Scores:** Impact 3 · Effort 2 · Risk 1 · Confidence 3 — read the call sites; `_shell_best_effort` was read via the worker's quote, not by me.

### ENHANCE-80 — Prefer no verdict over "low" when SELinux denials are unreadable
**Evidence:** `dfs/modules/security/selinux.py:198-200` `else: risk_level = "low"` / `"SELinux appears enforcing with limited immediately visible denial pressure."`; `policy_analysis.policy_readable` is recorded at `:173` but never read by `_posture`
**Symptom:** on an unrooted device both probes fail, `denial_count` is 0, and the single-line verdict an examiner quotes is `low`.
**Change:** carry "denials unreadable" into `_posture` and report `unknown`, naming the probe that failed.
**Scores:** Impact 3 · Effort 2 · Risk 1 · Confidence 4 — read `_posture` and the policy summary.## 4. Extend — what is missing

### EXTEND-1 — Make the PowerShell module's fallback invocation runnable
**Evidence:** `scripts/Dfs.psm1:71` `return 'python -m dfs'`; `:101` `$output = & $cmd $Command --format json 2>$null` (also `:182`, `:437`)
**Symptom:** the fallback returns a whole command line as one executable name. On the one host it exists for, every cmdlet throws and `Get-DfsDevices` reports an empty list — a failed listing read as no devices.
**Change:** return a token array and splat it at all three call sites; make a failed listing emit a diagnostic.
**Why it matters:** this is the product's central correctness property inverted inside its own automation surface.
**Scope:** 3 files, ~10 lines; no test covers the module.
**Scores:** Impact 3 (the PowerShell surface does not work off-PATH) · Effort 1 (a token array) · Risk 1 (no behaviour changes when `dfs` is found) · Confidence 5 (read all three call sites and the guard that does it right).
**Verification:** `Import-Module scripts/Dfs.psm1` in a shell without `dfs` on PATH; `Get-DfsDevices` returns devices rather than `@()`.

### EXTEND-2 — Give `Get-DfsCase` the metadata read the manual promises
**Evidence:** `docs/USER_MANUAL.md:325` `| Get-DfsCase | dfs case manifest | Reads and returns metadata from an existing case directory. |`; `scripts/Dfs.psm1:457-467` takes no parameters and pipes `Get-DfsCases` into `CaseId`/`Path` objects
**Symptom:** the table says metadata, the cmdlet lists directories; there is no way to ask about one case from PowerShell although `dfs case manifest --case-dir` does it.
**Change:** add `-CaseDir` that shells `case manifest`, keep the listing as `Get-DfsCaseList`, and update the table.
**Scope:** one function, ~12 lines; one manual row.
**Scores:** Impact 2 (a documented capability absent) · Effort 1 (wraps an existing command) · Risk 1 (additive parameter) · Confidence 5 (read both).
**Verification:** `Get-DfsCase -CaseDir <case>` returns the manifest object.

### EXTEND-3 — Align `New-DfsReport -Template` with the CLI's choices
**Evidence:** `scripts/Dfs.psm1:591` `[ValidateSet('technical', 'executive', 'timeline')]`; `dfs_headless_cli/report.py:209` `type=click.Choice(["technical", "executive"])`
**Symptom:** the wrapper validates a template the CLI has no renderer for, so `-Template timeline` binds and then fails downstream; `test-completion.ps1` checks subcommand tables, never wrapper option values.
**Change:** align the `ValidateSet` and extend the guard to wrapper values.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 5 — both lines read; the guard's checks were read.

### EXTEND-4 — Let `Start-DfsSnapshot` create the "full" snapshot the manual offers
**Evidence:** `docs/USER_MANUAL.md:327` `Creates a full or partial device forensic snapshot archive.`; `scripts/Dfs.psm1:539-547` `[Parameter(Mandatory)] [string]$Path` … `$args = @("forensics", "snapshot", "-s", $Serial, "--path", $Path)` — `--full` is never passed
**Symptom:** the documented full-device snapshot is unreachable from PowerShell; the operator must drop to the CLI.
**Change:** add `-Full`, make `-Path` mandatory only for the partial case.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 5 — read the function and the CLI option.

### EXTEND-5 — Name the case manifest correctly in the manual
**Evidence:** `docs/USER_MANUAL.md:324` `Initializes a forensic case folder structure and manifest.json.`; `dfs/core/_case_store.py:63` `return case_dir / "case_manifest.json"`
**Symptom:** a reader who follows the manual looks for a file that never exists, or creates one.
**Change:** correct the manual row (and `Dfs.psm1`'s synopsis for the same cmdlet).
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 5 — both lines read.

### EXTEND-6 — Remove the PowerShell knobs that do nothing
**Evidence:** `scripts/Dfs.psm1:51` `$script:DfsCmd = 'dfs'` is never read (`Get-DfsCommand` recomputes it); `Invoke-DfsJson`'s `-UseCache` switch is accepted and never read
**Symptom:** two settings that appear to configure the module change nothing, so a user "fixing" the invocation by editing `$script:DfsCmd` gets no error and no effect.
**Change:** delete them, or wire them.
**Scores:** Impact 2 · Effort 1 · Risk 1 · Confidence 4 — read the module; no caller passes `-UseCache`.

### EXTEND-7 — Record in the case whether a custody entry was sealed
**Evidence:** `dfs/core/custody.py:68` `if os.environ.get("DFS_SIGNING_KEY"):` — the seal is attempted only when an env var happens to be set, and `CustodyEntry` has no field for the outcome
**Symptom:** two entries look identical whether or not a seal was produced; a typo in the variable silently means nothing was sealed and the log cannot tell.
**Change:** add `sealed` and the signature path to the entry, set from the attempt, and render them.
**Scores:** Impact 2 · Effort 2 · Risk 2 · Confidence 4 — read the guard and the entry construction.

## 5. Rework — what has outgrown its design

### REWORK-1 — Stream the capture instead of materialising it

**Evidence:** `dfs-core/src/pcap.rs:1-9` (`MAX_PCAP_BYTES`/`MAX_PACKET_BYTES`), `:611-620` (whole file read), `:630-650` (`Vec` of packet slices and the two limit errors), `:150`/`:180` (`raw_payload: tcp_payload.to_vec()` per packet), `:668` (only the first 50 texts kept)
**Current assumption:** a capture is a small file that fits in memory, and every packet's payload is worth copying.
**Where it breaks:** the reader holds the file *and* a copy of every payload; at `MAX_PCAP_BYTES` (256 MB) that is roughly 2× in RAM, and `MAX_NATIVE_PACKETS` (250 000) turns a normal busy capture into a hard `Err` rather than a partial result. Two of the three limits are enforced by throwing away the whole analysis (ENHANCE-50), which is the tell that a cap was bolted onto a design that assumed it would never be hit.
**Archaeology:** `pcap.rs` is 1,195 lines, has no test reference in the survey, and its three limits read like three separate patches; the truncated-record `None` (ENHANCE-59) is the same shape.
**New decisions:** (1) stream from a `BufReader`, never hold the file; (2) copy a payload only for the ≤50 texts actually kept; (3) a cap yields a result with `truncated`/`packets_read`, never an error.
**Migration:** the JSON keys stay identical, so Python consumers are untouched; keep the file-size cap as a pre-flight, add the two new fields, and port the existing fixtures as the regression net. The truncated-record tests change from asserting `None` to asserting the error — that is the intended migration of meaning and should be stated in the changelog.
**First slice:** stop the per-packet `raw_payload` copy. It is local to `parse_ipv4`/`parse_ipv6`, needs no new API, and halves peak memory on its own.
**Scores:** Impact 3 (larger captures stop failing outright) · Effort 4 (a week: reader, both formats, tests) · Risk 3 (the one native path every network module calls) · Confidence 4 (read the reader, the loops and the limits).
**Verification:** the existing pcap fixtures produce byte-identical JSON; a 250 000-packet capture now returns a result with `truncated: true`; peak RSS measured before and after on the same fixture.

### REWORK-2 — Give the TUI an action model that can be stopped

**Evidence:** `dfs-tui/src/app/async_dispatch.rs:82-90` (`cancel_async` clears state immediately), `:163-180` (`thread::spawn` checking the token only around one blocking `bridge::call`), `:14-18` (`refresh_devices` bypasses the async path entirely), `dfs-tui/src/bridge.rs:48-90` (a result parsed field by field, failures dropped)
**Current assumption:** an action is one blocking callback call that either finishes or does not, and its result is a friendly dict.
**Where it breaks:** actions are now multi-minute acquisitions. Cancel cannot reach inside the call, so the UI frees itself while the device is still being copied and a second action can start against the same serial; the device refresh still runs inline; and a result whose fields do not extract degrades to "Operation failed". Three different patches — the token, the busy flag, the generic error string — each exist because the model has no notion of a job with stages.
**Archaeology:** the file carries the token, the receiver slot, `busy`, `progress` and `progress_label` as separate fields; `apply_result` special-cases `device.list`; the callback API already has a job object (`_tui_callback_helpers.py` builds `job_json`), which the TUI does not use for cancellation.
**New decisions:** (1) one job handle per action, carrying a cancellation flag the callback can read between stages; (2) `busy` derives from the handle, not from a local boolean; (3) every action goes through the same async path, including `device.list`.
**Migration:** the callback keeps its current signature; the job handle is passed through the existing params as an opaque id and read by the Python wrapper, which already builds job records. Old actions that ignore the id keep working, so this can land in stages.
**First slice:** route `refresh_devices` through `spawn_async` — ten lines, no new API, and it proves `apply_result` handles the async path for device payloads.
**Scores:** Impact 4 (a cancel that lies is worse than no cancel) · Effort 3 (two days across Rust and the Python wrapper) · Risk 3 (every TUI action) · Confidence 4 (read both sides of the boundary).
**Verification:** the TUI's existing action tests; a test with a fake callback that blocks until a flag is set, asserting `busy` stays true after cancel and that a second action is refused.

## 6. Considered and rejected

- **The forensics registry's failure-as-absent path (`_artifact_registry.py:177`)** — the highest-value defect in the last scan, already the subject of the open track `forensics_parse_failures_must_not_read_as_absent`.
- **Caps published as totals in ALEAPP, carving, timeline and the report templates** — F-5/F-6, open track `disclose_every_forensics_cap`.
- **Shot/Logcat/Reboot dispatching unimplemented device actions** — F-17, open track `wire_the_device_quick_actions`. ENHANCE-2 is the same *shape* in Rapid Triage but a different surface and different ids, so it is not a duplicate.
- **The WAL read without its header, the event-chain claim, the 100-row report CSV, exploit outputs unregistered, refusals unrecorded, BLE/MITM/deauth/USB success reporting, APK manifest defaults** — F-1…F-16, all with open tracks. Checked each candidate against `conductor/tracks/` before keeping it.
- **`dist/` holds 1.3.0 binaries against 1.4.0 sources** — recorded as a release limitation, and `check_bundle_version.py` already fails on it; rebuilding is a release step, not a code improvement.
- **The 47 files over 500 lines** — size alone is not a finding. `html_report.py` (2,585 lines) and `main_window.py` (1,499) are the two I read enough of to judge: both are cohesive per-topic and churn because the product grows, not because they mix concerns. `_bridge/java-bridge-preamble.js` is generated, so its size is a build fact.
- **204 source modules with no test reference** — most are `__init__.py` re-exports, generated catalogs, or Rust modules covered through the Python surface. The two real gaps I found became findings (the pcap reader's truncated-record tests, ENHANCE-59, encode the defect; the PowerShell module has no test at all, EXTEND-1).
- **`unwrap()`/`expect()` in `dfs-core`** — I swept for panics that device data can reach and found the two candidates guarded (`wps.rs:14` is fed a `{:08}` `u32`; `binary.rs:145-160` is behind a `data.len() < 16` check). Reporting them would have been an assertion, not a finding.
- **Lint, formatting, annotation coverage, coverage percentage targets** — the project already runs `ruff`, `ty` and a coverage floor in CI; nothing here changes behaviour.
- **Replacing the Click CLI's lazy groups or the Jinja report pipeline** — no named limit being hit; both work.
- **A "copy diagnostics" button, a log viewer, a plugin capability manifest** — plausible Extend items with no artifact in the repo signalling the gap. The plugin loader already documents its isolation story; adding a button is a product decision, not an improvement to written code.

## 7. Worth a look, if you are in there anyway

These are unverified (Confidence 1–2); none is a recommendation.

1. **`install-pwsh-completion.ps1:35-39`** declares `[ValidateSet('pwsh','powershell')] [string]$Shell = 'auto'`, while its sibling `Install-DfsModule.ps1:48` includes `'auto'` in the set. I cannot say without PowerShell 5.1/7 whether binding rejects the default or only a passed value. If it rejects, the script cannot run without `-Shell`.
2. **The device dock is found by discovery order** — `main_window.py:1356` `dock = next(iter(self.findChildren(QDockWidget)), None)` — so a dock created earlier would silently receive the device panel. Nothing is wrong today; a fourth dock makes it wrong.
3. **The case browser reconnects `selectionChanged` on every refresh** (`case_browser.py:232` is inside `_populate_table`), so one click runs the handler N times after N refreshes. The handler is idempotent, so this is invisible until it is not.
4. **`dfs/modules/runtime/scripts/ssl_bypass.js:120`** `} catch (_err) {}` closes the native BoringSSL/Flutter/Cronet stage while the six Java hooks still report success, so a Cronet target can read "pinning bypass loaded" with nothing hooked. I did not establish which targets actually reach that branch.
5. **`dfs/modules/security/network_scan.py:34-91`** `_RE_NETSTAT` assigns a UDP row's pid/program column to `state`, which cannot be confirmed without a real `toybox netstat` layout.

## Appendix — survey summary

- Files scanned 2,643 (source 469, tests 296); source lines 129,092, mean 275.2, median 182; test ratio 0.63.
- Languages: Python 637 files/148,033 lines; Rust 116/25,323; JavaScript 5/13,945 (13,661 of it the generated preamble); PowerShell 5/1,612; Shell 1/105.
- Files over 500 lines: 47. Largest: `java-bridge-preamble.js` 13,661 (generated), `action_field_specs.py` 4,923 (generated), `html_report.py` 2,585, `_bip39_words.py` 2,055 (data), `main_window.py` 1,499, `pcap.rs` 1,195.
- Author markers: 1 (`BUG`), in the generated JS.
- Tests: 2,346 collected in 267 files (last full run, 2026-10-31); source modules with no test reference: 204.
- Churn (90 days, 129 commits, 1,417 files): `CHANGELOG.md` 64, `conductor/tracks.md` 36, `docs/USER_MANUAL.md` 15, `conductor/audits/README.md` 13, `ci.yml` 12, `dfs_headless_cli/forensics.py` 11, `dfs/core/_case_reporting.py` 11.
- Declared dependencies: `dfs-core` 17 crates (`rusqlite`, `goblin`, `ring`, `aho-corasick`, `rayon`, `pyo3`, …); `dfs-tui` 8 (`ratatui`, `crossterm`, `pyo3`, `arboard`, …); Python extras 82 entries; `kokertechdfs` pins `dfs==1.4.0`.
- Report shape: 89 findings — 80 Enhance, 7 Extend, 2 Rework — under the 100 cap. Every `path:line` in this file was resolved against the tree by a script after the draft (`checked 124 citations, 0 failure(s)`), and each cited line was printed from disk and read before it was used.

Start with ENHANCE-1 and EXTEND-1: both are an hour, both are in the "failure must not read as absence" family this codebase already treats as its contract, and neither touches a path another open track is working in. Say which one you want and I will turn it into a conductor track with red tests first.
