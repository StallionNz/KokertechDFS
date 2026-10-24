# Audit: Dfs — all modes — 2026-10-25

**Scope:** the whole repository at `C:/Projects/Dfs`, excluding `.venv`, `.venv-312`, `dist`, `build`, `_audit*`, `conductor/archive` and `.agents` (the first four are machine output; the last two are history and tooling, not product code).
**Source ref:** `b63f255` on `main`; worktree clean.
**Load assumed:** one examiner on a workstation, with cases up to a few thousand artifacts and evidence sets up to tens of GB. No concurrent multi-client load is claimed anywhere in this repository.
**Method:** mechanical sweep (`audit_sweep.py` → `_audit6/`), one delegated reading pass per mode, cross-mode deduplication, then a coordinator verification pass that re-read the cited lines for the highest-severity findings (13 citations across `dfs/core/`, `dfs/modules/`, `kokertechdfs/ui/`, `packaging/` and `.github/workflows/`) and found each one present as described; the finished report then passed `check_citations.py` (136 citations resolved, 67 finding blocks, 0 errors).

## Executive summary

| Severity | Count |
|---|---|
| critical | 0 |
| high | 5 |
| medium | 37 |
| low | 23 |
| info | 2 |

**Findings:** 69 in seven modes (repo 10, security 8 confirmed + 2 needs_validation, spec 9, perf 10, ui 10, release 10, diff 10). `spec` produced nine because the rest of its criteria are demonstrably met; see the note in that section.
**Recommendation:** hold the next bundle release on REL-1/DIFF-1 (the engine-only spec still ships the broken CLI) and REL-2 (nothing in CI builds or starts a frozen bundle); fix UI-1 and PERF-1 next, because both put a wrong outcome in front of the examiner.
**Coverage:** sweep profiled 3,429 files (703 tier-1 source); every mode's section names what it read.

## What this project does

Dfs is an offline Android forensics and security-research tool: a Python engine with a Rust extension, driven by a PySide6 desktop app, a Click CLI and a Rust TUI. It acquires, verifies and reports evidence, and the reports are meant to be defensible in front of a third party. Its central correctness concern is therefore that a failure must never render as an absence of evidence — several findings below are that same defect in a new place.

## Findings

Sixty-nine findings across seven modes. Each mode keeps its own axis and its own
priority order; findings from different modes are not ranked against one another.
Severity is the audit's, not a cross-mode priority.

## diff mode

**Scope:** base `2d8ec5b`, head `b63f255`, 20 commits, 73 files, ~1,870 inserted lines; worktree clean.

| Severity | Count |
|---|---|
| high | 1 |
| medium | 5 |
| low | 4 |

### [P1] DIFF-1 · high — Bundle the lazy CLI groups in the engine-only spec too
**Where:** `packaging/dfs.spec:92`, `packaging/kokertechdfs.spec:162`
**Evidence:** `packaging/dfs.spec` still ends its hidden-import list at `'dfs.dfs_core',` (line 92) and analyses `scripts/freeze_cli_entry.py`, which imports `dfs_headless_cli.main` and resolves every command group through `importlib`. The sibling spec gained `*CLI_COMMAND_MODULES` at line 162 from the same `_LAZY_COMMANDS` table.
**Scenario:** Build `pyinstaller packaging/dfs.spec` and run `dist/dfs/dfs.exe report generate --case-dir <case>` or any other lazily registered group.
**Consequence:** The engine-only bundle keeps exactly the failure the change describes: `ModuleNotFoundError: No module named 'dfs_headless_cli.report'`. A fix applied to one of two build configs leaves the second shipping a broken CLI.
**Fix:** Import `_LAZY_COMMANDS` in `dfs.spec` and append the same `*CLI_COMMAND_MODULES` to its `core_hiddenimports`.
**Verify:** `pyinstaller packaging/dfs.spec && ./dist/dfs/dfs.exe report generate --case-dir <case> --output <tmp>/r.html` exits 0 (it exits 1 today).
**Confidence:** high — both specs analyse the same entry point; only one was changed.

### [P1] DIFF-2 · medium — Give a directory pull the same partial-then-publish rule
**Where:** `dfs/modules/exploitation/adb_tcp/extractor.py:406`, `:410`
**Evidence:** `pull_directory` still hands adb its final destination: `[self._adb_path, "-s", target, "pull", remote_dir, str(local_dir)]`, then `if result.return_code == 0: return True, local_dir`. `pull_file` in the same class now pulls to `.{name}.part` (line 362) and publishes with `os.replace` (line 371).
**Scenario:** A physical extraction or `pull_directory` call is cut off by a timeout or an unplug; adb has already written part of the tree into `local_dir`.
**Consequence:** The call reports failure, but a partially populated directory stays at the destination the caller treats as the extracted artifact. A later read, or a retried pull adb merges into it, presents an incomplete acquisition as complete — the defect the change fixed for single files and `AdbClient.pull`.
**Fix:** Pull into `local_dir.with_name(f".{local_dir.name}.part")`, discard it on failure and on a non-zero exit, and `os.replace` it into place only after adb reports success.
**Verify:** Add a `pull_directory` twin of `test_a_failed_pull_file_leaves_no_truncated_image` in `tests/unit/test_adb_tcp_extractor_paths.py`; it fails against the current code.
**Confidence:** high — read the sibling method and the fixed one side by side.

### [P1] DIFF-3 · medium — Keep the private evidence copy inside the case, not the system temp directory
**Where:** `dfs/core/sqlite_io.py:99`, `:102`
**Evidence:** `copy_dir = pathlib.Path(tempfile.mkdtemp(prefix="dfs-evidence-"))` followed by `shutil.copyfile(path, copy)`. The only deletion is in `_PrivateCopyConnection.close`, so a process that dies before `close()` leaves the directory.
**Scenario:** Analyse a WAL-mode messaging, browser or credential database and interrupt the process (Ctrl-C during a long parse, task kill, power loss) before the connection closes.
**Consequence:** A complete, cleartext copy of the evidence sits in `%TEMP%`/`/tmp`, outside the case, the manifest and the bundle, and unrecorded by any acquisition log. The project's own rule for capture files says the system temp directory is somewhere the OS may clear and another local user may read (`dfs/modules/exploitation/wifi/handshake.py:169-171`); a case inspector cannot find this copy because it never left the workstation's scratch space into a registered path.
**Fix:** Create the copy under the case the read belongs to (the existing `dfs.core.security.secure_temp_dir` helper) or register the directory with `atexit`, so an interrupted read is still cleaned up and the path is inside the custody boundary.
**Verify:** A test that opens a WAL database in a child process, terminates it mid-read and asserts no `dfs-evidence-*` directory survives in `tempfile.gettempdir()`; today one does.
**Confidence:** high — traced the copy, the cleanup hook and every cleanup path.

### [P1] DIFF-4 · medium — Do not turn an arbitrary directory into a case store when a scope is created
**Where:** `dfs/modules/exploitation/authorization.py:217`, `dfs/core/_case_store.py:215`
**Evidence:** `if case_dir is not None: self._record_scope(scope, case_dir, dry_run=dry_run)`; `CaseStore.open` begins with `case_dir.mkdir(parents=True, exist_ok=True)` and then `store._initialize_schema()`.
**Scenario:** `dfs exploit --lab-mode --case-dir C:/work/target wifi ...` where the operator typed a directory that is not a case workspace (the group's option accepts any existing directory).
**Consequence:** The command silently creates a store and its schema in that directory and writes `exploit.scope_created` there. A later `report integrity`, `case record`, GUI case view or bundle export on that path sees a case with no artifacts (`empty`) instead of "this is not a case", and the exploit trail now lives in a directory the case workflow never created. The new test only proves that a path which is a *file* fails; an empty directory succeeds.
**Fix:** Require an existing case (`CaseStore.exists(case_dir)` or a manifest) before writing, and raise `AuditTrailError` naming the path otherwise.
**Verify:** `create_scope(case_dir=<fresh empty tmp dir>)` succeeds and leaves a store today; after the fix it raises and the directory stays empty.
**Confidence:** high — read `CaseStore.open` and the new call site.

### [P1] DIFF-5 · medium — Say the trail write failed instead of "Unexpected error"
**Where:** `dfs/core/cli_instrumentation.py:81`, `dfs_headless_cli/exploit/__init__.py:80`
**Evidence:** `DfsCommand.invoke` ends with `except Exception:` … `raise click.ClickException(f"Unexpected error while running {ctx.command_path}")`. Only `create_scope` is wrapped in `except AuditTrailError` (line 80); `record_operation` calls such as `dfs_headless_cli/exploit/wifi.py:293` are not.
**Scenario:** A live handshake capture or rogue-AP deployment succeeds, then the case store cannot be written (disk full, store locked by the GUI, case directory removed).
**Consequence:** `AuditTrailError` falls into the generic handler, so the operator reads `Unexpected error while running dfs exploit wifi handshake-capture`. The action did happen and the record did not; the message says neither, and the specific text exists only in the log. An operator who reads it as "nothing happened" may repeat an already-executed deauthentication.
**Fix:** Catch `AuditTrailError` next to `DfsError` in `DfsCommand.invoke` (or make it a `DfsError`) so its own message reaches Click, and keep the per-command JSON write ahead of the trail write.
**Verify:** CLI test with a blocked case directory: today `result.output` contains "Unexpected error"; after the fix it names the case write.
**Confidence:** high — followed `AuditTrailError` through both CLI layers.

### [P2] DIFF-6 · medium — Record an operation in the case even when its scope came from another manager
**Where:** `dfs/modules/exploitation/authorization.py:381`
**Evidence:** `scope = self._scopes.get(scope_id)` followed by `if scope is not None: self._record_operation_in_case(scope, record)`. There is no other path from `record_operation` to the case store.
**Scenario:** A second process, or a manager after `reset_authorization_manager()`, calls `record_operation(scope_id=<id it read from the event log>)` for an operation it just ran.
**Consequence:** The record is appended to the process list and returned as a normal result with `case_event_id is None`; the case contains no `exploit.operation` row and nothing warns. The class docstring now promises the trail outlives the process, and this path is exactly the one it cannot cover.
**Fix:** Look the scope up in the case's event chain when it is not in memory (or take `case_dir` on `record_operation`) and write the row, or raise when the scope is unknown instead of skipping silently.
**Verify:** `manager.record_operation(scope_id="not-mine", ...)` leaves no `exploit.operation` event today; after the fix it either writes one or raises.
**Confidence:** high — read the lookup and the only writer.

### [P3] DIFF-7 · low — Do not claim a deauthentication that never ran
**Where:** `dfs/modules/exploitation/wifi/handshake.py:326`, `:365`
**Evidence:** `deadline = start_time + timeout_s`; the loop breaks on `if remaining <= 0` before the `if not deauth_sent:` block that sends it, and the fallback is `result.error = "Handshake not captured after deauth"`.
**Scenario:** `dfs exploit wifi handshake-capture --deauth --timeout 0` (accepted: `type=float`, no range) or any window that has already elapsed when the capture starts.
**Consequence:** The result says the check failed after a deauthentication that was never sent, naming a cause that did not happen — the same class of wrong-cause message the change set out to remove.
**Fix:** Reject a non-positive `--timeout` at the Click boundary, and use the deauth wording only when `deauth_sent` is true.
**Verify:** Extend `test_deauth_capture_uses_its_timeout_window` with `timeout_s=0` and assert the error names the window, not a deauthentication.
**Confidence:** high — read the loop order and the fallback message.

### [P3] DIFF-8 · low — Remove the partial when publishing fails
**Where:** `dfs/core/adb.py:327`
**Evidence:** `os.replace(partial, local_path)` follows the `try: self.run(...) except BaseException: discard_partial_transfer(partial); raise` block; only a failing `self.run` discards anything.
**Scenario:** `os.replace` raises — the destination exists as a directory, the file is locked by a parser, or permissions changed mid-pull.
**Consequence:** The error propagates but `.<name>.part`, a complete copy of the pulled evidence, stays in the destination directory: unregistered, absent from the manifest and outside the bundle. Nothing deletes it until the next pull of the same name.
**Fix:** Wrap the replace in `try: … except BaseException: discard_partial_transfer(partial); raise`.
**Verify:** Unit test that monkeypatches `os.replace` to raise and asserts the destination directory holds no file afterwards.
**Confidence:** high — the replace sits outside the guarded block.

### [P3] DIFF-9 · low — Correct the executive-seal test count in the changelog
**Where:** `CHANGELOG.md:48`
**Evidence:** `Pinned by six tests in` — `tests/unit/test_record_verdict_surfaces.py` holds five executive-seal tests: `test_the_executive_seal_names_the_custody_chain`, `test_a_modified_artifact_is_an_invalid_chain_not_a_case_verdict`, `test_a_missing_artifact_is_an_unverified_chain`, `test_an_empty_inventory_claims_no_custody_verification`, `test_a_report_without_an_integrity_block_claims_no_custody_verdict`.
**Scenario:** A reader counts the tests, or treats the number as coverage evidence for the release.
**Consequence:** The release note overstates coverage by one in the file kept honest on purpose; the next audit re-measures it and reports drift.
**Fix:** `six` → `five`.
**Verify:** `pytest tests/unit/test_record_verdict_surfaces.py -k executive --collect-only` prints 5 tests.
**Confidence:** high — counted the tests in the file the note names.

### [P3] DIFF-10 · low — Fail the bundle build with a named message when the engine is missing
**Where:** `packaging/kokertechdfs.spec:58`
**Evidence:** `from dfs_headless_cli.main import _LAZY_COMMANDS as _LAZY_CLI_COMMANDS` executes while the spec is evaluated, ahead of the docs guard that refuses with an actionable `RuntimeError`.
**Scenario:** `pyinstaller packaging/kokertechdfs.spec` in a clean checkout where the engine was never installed (`uv sync`/`maturin` not run).
**Consequence:** The build dies with a bare `ModuleNotFoundError` traceback from inside the spec file, not with the spec's own sentence naming what to do — the file already applies that standard to the documentation directory.
**Fix:** Wrap the import in `try/except ImportError` and raise `RuntimeError` naming `uv sync` and the `cargo`/PATH trap.
**Verify:** Run PyInstaller in an environment without `dfs` installed and read the message; today it is a traceback.
**Confidence:** high — the import runs at spec evaluation, before any guard.

**Pre-existing (not introduced here):**
- `DfsCommand.invoke` logs every CLI parameter through `_safe_value`, which truncates but does not redact `--token` and `--password` (`dfs/core/cli_instrumentation.py:44`) — real, and in the same exception handler this diff reads, but present before the change; the security worker owns it.
- The operator manual documents no `handshake-capture` options at all (`docs/USER_MANUAL.md`) — the new `--timeout` joins an undocumented command rather than becoming undocumented itself.
- `AdbClient.pull` publishes with `os.replace` but never fsyncs the file or its directory, so a power loss can leave a destination with incomplete bytes — a durability gap the partial-publish rule does not claim to close, predating this change, and no test here can demonstrate a power cut.

**Considered and dropped:**
- Do not copy the whole database to read its log (`dfs/core/sqlite_io.py:102`) — the copy is certain but the wall-clock cost is unmeasured, and it shares its root file with DIFF-3.
- Do not lock the file with `immutable=1` while another process may write it (`dfs/core/sqlite_io.py:119`) — the semantics are certain, but no writer exists on this repo's evidence path today, so the effect is latent.

## repo mode

**Scope:** whole tree at `b63f255` — `dfs/core`, `dfs/modules` (extraction, forensics, intelligence, crypto-wallet, reporting), `dfs_headless_cli`, `kokertechdfs`, packaging and docs; correctness, scale, tests, lean and docs axes, with security depth left to that mode.

| Severity | Count |
|---|---|
| high | 0 |
| medium | 6 |
| low | 4 |

### [P2] REPO-1 · medium — Stop reporting a failed wallet lookup as an address with no funds
**Where:** `dfs/modules/crypto_wallet/wallet.py:458-460`, `dfs/modules/crypto_wallet/wallet.py:505-507`
**Evidence:** `except Exception:` → `log.warning("wallet_lookup_failed", exc_info=True, kind=k, address=a)` → `return WalletLookup(address=a, kind=k, balance=None, tx_count=None, raw={})`, and in `list_wallet_transactions` the same handler returns `[]`. `WalletLookup` carries only address/kind/balance/tx_count/raw, so a timeout, a 429 and a genuine zero-balance answer are the same object.
**Scenario:** api.blockcypher.com is unreachable, rate-limits the call, or returns a non-JSON body; `lookup_wallet_address` catches it and returns `balance=None`.
**Consequence:** The report shows an address whose balance could not be read exactly as it shows one with no balance and no history — a failed read presented as absence of evidence.
**Fix:** Give `WalletLookup` a status (ok/empty/failed) and an error field, fill them in the `except` branch, and return a result object from `list_wallet_transactions` rather than a bare list.
**Verify:** `pytest tests/unit/test_wallet_lookup.py -k 'failure'` (new test: the HTTP call raises, `result.status == "failed"`)
**Confidence:** high — both paths read in full; `WalletLookup` has no field able to carry the failure.

### [P2] REPO-2 · medium — Stop asserting a root requirement when the provider query merely found nothing
**Where:** `dfs/modules/extraction/sms.py:78-88`, `dfs/modules/extraction/call_logs.py:62-73`, `dfs/modules/extraction/contacts.py:77-86`, `dfs/modules/extraction/_provider_query.py:97-104`
**Evidence:** `if rows: return [...]` then `raise DeviceError("Root required to access mmssms.db")`, while `provider_query`'s docstring says it "Returns an empty list when the device rejects both forms (missing permission, unknown URI, shell error) so callers can fall back or raise as appropriate" and its bare-query fallback returns `[]` on failure.
**Scenario:** An unrooted device with an empty SMS inbox, or one whose content provider refuses the query (permission denied), is extracted; `provider_sms_rows` returns `[]` in both cases.
**Consequence:** An empty inbox is reported as "Root required", and a permission failure gets the same message, so an operator cannot tell an unreadable source from an empty one; call logs and contacts share the shape.
**Fix:** Make `provider_query` return an outcome (rows plus a failed flag, or raise a read error) and let callers distinguish an empty successful query from a rejected one.
**Verify:** `pytest tests/unit/test_extraction_sms.py -k 'empty_provider'` (new test: a fake provider returning no rows yields an empty result, not `DeviceError`)
**Confidence:** high — the docstring and all three callers read together.

### [P2] REPO-3 · medium — Stop resetting an indicator's first_seen on every feed sync
**Where:** `dfs/modules/intelligence/ioc_db.py:51-54`
**Evidence:** `cur.execute("INSERT OR REPLACE INTO iocs(ioc, kind, source, first_seen) VALUES (?, ?, ?, ?)", (r.ioc, r.kind, r.source, float(r.first_seen)),)` with `ioc` as `TEXT PRIMARY KEY`: the day-1 row is deleted and reinserted with the day-30 timestamp.
**Scenario:** The same IOC arrives from a feed on day 1 and again on day 30, and `add_iocs` is called with the feed's sync time.
**Consequence:** `first_seen` always reads as the latest sync, so `list_iocs`'s `ORDER BY first_seen DESC` is a sync order rather than a history, and an examiner dates the indicator wrongly.
**Fix:** `INSERT ... ON CONFLICT(ioc) DO UPDATE SET kind=excluded.kind, source=excluded.source`, leaving the stored `first_seen` in place.
**Verify:** `pytest tests/unit/test_ioc_db.py -k 'first_seen'` (new test: add the same IOC twice with different timestamps, assert the earlier is kept)
**Confidence:** high — schema and upsert read together.

### [P2] REPO-4 · medium — Report a missing column instead of silently selecting NULL for it
**Where:** `dfs/modules/extraction/sms.py:32-34`, `dfs/modules/extraction/_browser_parse_chrome.py:56-58`, `dfs/modules/extraction/_browser_parse_firefox.py:24-26`, `dfs/modules/extraction/messaging.py:147-155`, `dfs/modules/extraction/contacts.py:51`
**Evidence:** `"SELECT address, body, date, type FROM sms ORDER BY date DESC LIMIT ?"`, then `"SELECT address, body, date, NULL as type FROM sms ORDER BY date DESC LIMIT ?"`, then `"SELECT address, body, NULL as date, NULL as type FROM sms LIMIT ?"` — the first query that executes wins, and every column it could not select becomes NULL.
**Scenario:** An Android build (or Chrome/Firefox/WhatsApp schema) whose timestamp column is named differently or absent; step 2 or 3 succeeds and the whole batch comes back with `date_ms=None`.
**Consequence:** The extraction reports messages with no timestamp as data rather than as a failed projection, and the third step silently changes the sort order from `date DESC` to insertion order.
**Fix:** Track which columns each query actually selected and return that projection (or a per-column acquisition error) instead of substituting NULL.
**Verify:** `pytest tests/unit/test_extraction_sms.py -k 'missing_date'` (new test: an `sms` table without a date column reports the missing column)
**Confidence:** high — the ladder is readable in five parsers and each step substitutes NULL.

### [P2] REPO-5 · medium — Report a capped SQLite analysis as truncated
**Where:** `dfs/modules/forensics/sqlite_analyzer.py:59-60`, `dfs/modules/forensics/sqlite_analyzer.py:128-129`
**Evidence:** `"SELECT type, name, tbl_name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name LIMIT ?"` with `(max_tables * 4,)`, and `summary: {"table_count": len(tables), "object_count": len(objects), ...}` with no truncated or hidden field.
**Scenario:** A database with more than `max_tables` (200) tables; `sqlite_master` is read with `LIMIT 800` and the caller is never told anything was left out.
**Consequence:** The report and the CLI say `table_count: 200` for a 500-table database, and the missing 300 are indistinguishable from tables that do not exist.
**Fix:** Select `max_tables * 4 + 1` objects (or count `sqlite_master` separately) and add `truncated` / `hidden_count` to the summary when the cap is hit.
**Verify:** `pytest tests/unit/test_forensics_sqlite_analyzer.py -k 'truncated'` (new test: `max_tables + 5` tables report `truncated=True`)
**Confidence:** high — the LIMIT has no companion count or flag in the payload.

### [P2] REPO-6 · medium — Stop holding the HTTP rate-limit lock while sleeping
**Where:** `dfs/core/http.py:250-259`
**Evidence:** `with _rate_lock:` → `last = _rate_last_call.get(host)` → `wait = min_interval - (now - last)` → `if wait > 0: time.sleep(wait)` → `_rate_last_call[host] = time.monotonic()`; the sleep is inside the lock.
**Scenario:** Two threads fetch from different hosts with `rate_limit_per_s=1.0`; the first waits up to a second inside the lock and the second cannot even read its own host's timestamp.
**Consequence:** The limiter serialises every HTTP caller in the process instead of per host, so N concurrent lookups cost N × wait and a slow host stalls unrelated requests.
**Fix:** Compute the wait under the lock, release it, sleep, then re-acquire to record the new timestamp (or keep one lock and timer per host).
**Verify:** `pytest tests/unit/test_core_http.py -k 'rate_limit_concurrent'` (new test: two threads on different hosts finish in well under 2 × interval)
**Confidence:** high — the function read in full; the sleep is inside the `with` block.

### [P3] REPO-7 · low — Stop inventing first_seen for indicators taken from a feed snapshot
**Where:** `dfs/modules/intelligence/ioc_db.py:244`, `dfs/modules/intelligence/ioc_db.py:193`, `dfs/modules/intelligence/ioc_db.py:218`
**Evidence:** `out.append(IocRecord(ioc=value, kind=kind, source=url, first_seen=now()))` — every feed loader stamps the import time, and the pulse payload's own creation/modified times are never read.
**Scenario:** An OTX pulse created three months ago is imported today.
**Consequence:** The database records the import time as the discovery time, so anything ordering indicators by `first_seen` states when Dfs ran, not when the indicator appeared.
**Fix:** Use the feed's own timestamp when the payload has one, fall back to import time, and name the field for what it holds.
**Verify:** `pytest tests/unit/test_ioc_db.py -k 'feed_timestamp'` (new test: a pulse with created/modified fields yields that timestamp)
**Confidence:** high — every loader read; none consults payload time.

### [P3] REPO-8 · low — Report a TAXII parse failure instead of mining the broken body as text
**Where:** `dfs/modules/intelligence/ioc.py:256-257`, `dfs/modules/intelligence/ioc.py:135-136`
**Evidence:** `except Exception:` → `return detect_iocs(raw, location=objects_url)` — a JSON or STIX shape error becomes a text-mining pass over the raw response body.
**Scenario:** A TAXII server returns an HTML login page, a truncated JSON body, or a bundle shape that `parse_stix_bundle_for_iocs` rejects.
**Consequence:** The load returns whatever IOC-shaped strings appear in the error page and reports success — a broken feed silently becomes fabricated intelligence.
**Fix:** Catch the parse error, record it as an acquisition failure for the feed, and return no indicators; keep text mining for sources that are actually text.
**Verify:** `pytest tests/unit/test_ioc.py -k 'taxii_parse_failure'` (new test: a non-JSON body yields a failed result, not mined indicators)
**Confidence:** high — both loaders swallow the error into `detect_iocs`.

### [P3] REPO-9 · low — Do not promote a child whose parent fell outside the chain cap to a root
**Where:** `dfs/modules/reporting/html_report.py:2443-2456`, `dfs/modules/reporting/html_report.py:2486`
**Evidence:** `selected = list(nodes)[:_CHAIN_MAX_NODES]`, then `for parent_id in node["parent_ids"]: if parent_id in present:` and finally `node["is_root"] = not node["parents"]` — computed from the filtered parent list.
**Scenario:** A case with more than 60 artifacts where an early artifact names a later-registered one as its parent, and the parent falls outside the first 60.
**Consequence:** The surviving child is drawn as a graph root, so the rendered evidence chain asserts a dependency-free origin for an artifact that has a parent.
**Fix:** Mark a node whose parent is hidden instead of treating it as a root, or cap whole subtrees rather than the first N nodes.
**Verify:** `pytest tests/unit/test_reporting_html.py -k 'chain_cap_hidden_parent'` (new test: a 70-node inventory with a late parent keeps `is_root` False)
**Confidence:** high — the cap and the edge filter read together.

### [P3] REPO-10 · low — Stop stat-ing the whole HTTP cache directory on every cache write
**Where:** `dfs/core/http.py:203`, `dfs/core/http.py:210-212`
**Evidence:** `_evict_disk_cache()` is called at the end of every `_cache_put`, and `_evict_disk_cache` sorts entries by `key=lambda p: p.stat().st_mtime`.
**Scenario:** The cache holds its configured 1,024 entries and a lookup writes one more.
**Consequence:** Every cache write pays ~1,024 filesystem metadata calls to evict at most a handful of files, turning the write into an O(n) scan that can dominate the request it was meant to accelerate.
**Fix:** Evict only when the count exceeds the limit by a margin, or evict from in-memory LRU state instead of re-stat-ing the directory each time.
**Verify:** `pytest tests/unit/test_core_http.py -k 'evict'` (new test: N writes against a full cache perform at most one directory scan)
**Confidence:** high — the eviction call is unconditional in `_cache_put`.

**Considered and dropped:**
- Bound the per-address wallet lookups instead of one request per address at 1/s — real cost, but the address count per file is unmeasured and the same code already carries REPO-1's failure-reporting defect.
- Percent-encode the wallet address before putting it in the API path — medium confidence: what callers actually pass is not established in the repository.

## security mode

**Scope:** trust boundaries in the Python engine and the Qt viewer — untrusted archive, APK, SQLite and HTTP input, archive extraction and path handling, subprocess/`su`/ADB invocations, secret-bearing CLI options, the HTTP client and its cache, encrypted snapshots, and manifest text rendered into a Qt label.

| Severity | Count |
|---|---|
| high | 0 |
| medium | 5 |
| low | 3 |

### [P1] SEC-1 · medium — Quote for the `su -c` wrapper, not only for a bare shell
**Where:** `dfs/modules/credentials/_passkey_exports.py:25`, `dfs/modules/extraction/_browser_common.py:48`, `dfs/modules/extraction/messaging.py:73`, `dfs/modules/credentials/fido2.py:137`, `dfs/modules/apk/device_pull.py:148`
**Evidence:** `sh_quote` returns a single-quoted string with embedded quotes escaped, and every caller embeds that result inside a double-quoted wrapper: `f'su -c "cp {_sh_quote(remote)} {_sh_quote(tmp_remote)} 2>/dev/null || cat …"'`. The escaping is right for a bare shell and wrong one level down: a path containing a double quote ends the outer `su -c "…"` string and the remainder is parsed as shell by root on the device. Four copies of the helper exist.
**Scenario:** An app on the examined device stores a path containing a double quote in a database the extractor reads (browser download path, message attachment, passkey file path); `dfs extract browser` / `dfs extract messaging` / the passkey pull copies it through `su -c "cp …"`.
**Consequence:** The crafted remainder runs as a root shell command on the device during acquisition — arbitrary file deletion or modification on the device the tool exists to preserve, with the acquisition log naming no cause. The device already has code execution, so the loss is evidence integrity and attribution, not host compromise.
**Fix:** Escape for the context actually used — pass the operands positionally (`su -c 'cp -- "$1" "$2"' sh <args>`) or drop the double-quoted wrapper and rely on `shlex.quote` per operand. One helper, four call sites.
**Verify:** `pytest tests/unit/test_sh_quote.py -k wrapper` — build the command for a remote path containing `"` and `$(id)`, parse it with `shlex.split`, assert argv is the intended `su`, `-c`, `cp`, path, target; plus a test that `sh_quote` exists once.
**Confidence:** high — every call site read; the 2026-10-21 scan recorded the same defect and no fix landed.

### [P1] SEC-2 · medium — Write the snapshot key with owner-only permissions
**Where:** `dfs/modules/forensics/snapshot.py:127`
**Evidence:** `key_path = output_path.with_suffix(output_path.suffix + ".key")` then `key_path.write_bytes(key)` — no `os.chmod`, no `os.open` mode, so umask 022 leaves the AES-256-GCM key at 0644 beside the ciphertext. `dfs/core/http.py:84` does the same job correctly with `os.chmod(path, 0o600)`.
**Scenario:** An examiner creates an encrypted snapshot of `/data/data` on a shared workstation (`dfs forensics snapshot --encrypt`); another local account or process lists the case directory.
**Consequence:** The key is readable by every local user, so the snapshot's encryption protects nothing against the threat it exists for, and the key travels with the case if the bundle is copied.
**Fix:** Create the file with `os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)` and write through that descriptor.
**Verify:** `pytest tests/unit/test_forensics_snapshot.py -k key_mode` — create an encrypted snapshot in `tmp_path` and assert `stat.S_IMODE(key.stat().st_mode) & 0o077 == 0`; fails today.
**Confidence:** high — the write is the only line touching the key path, and the module sets no mode.

### [P1] SEC-3 · medium — Redact secret-bearing CLI options before they are logged
**Where:** `dfs/core/cli_instrumentation.py:44`, `dfs_headless_cli/intel.py:346`, `dfs_headless_cli/exploit/wifi.py:326`
**Evidence:** `params = {k: _safe_value(v) for k, v in (ctx.params or {}).items()}` maps every Click parameter through `_safe_value`, which truncates long strings but returns short ones verbatim; `log.info("cli_start", command=…, params=params)` writes them out, and the unexpected-exception branch puts the same dict into `error_report.capture(…, extra={"params": params})`, whose `format_report` prints `Extra : {…}`. `--token` is declared at `intel.py:346`, `--password` at `intel.py:348` and `dfs_headless_cli/exploit/wifi.py:326`.
**Scenario:** `dfs intel taxii … --token <value>` on a case where the network call fails, or any command that raises after parsing a secret option.
**Consequence:** A live TAXII credential (or the WiFi password of a lab rogue AP) reaches the terminal, whatever log the run feeds, and the paste-ready error report the product invites users to file; rotation is the only remedy once it is in a ticket.
**Fix:** In the caller of `_safe_value`, replace the value of any key matching `password|passwd|token|secret|api_key|key` with `"***"` for the record only; execution keeps the real value.
**Verify:** `pytest tests/unit/test_cli_instrumentation.py -k redacts` — invoke with `--token <sentinel>` against a fake failure and assert the sentinel is absent from `caplog.text` and from `format_report(...)`.
**Confidence:** high — the params dict is built from `ctx.params` with no key filter, and the two secret options are in the tree.

### [P2] SEC-4 · medium — Cap the response body the threat-intel client reads
**Where:** `dfs/core/http.py:320`, `dfs/core/http.py:430`
**Evidence:** `conn = http.client.HTTPSConnection(host, timeout=timeout_s, context=ctx)` is followed by `data = resp.read()`. The timeout bounds each socket operation; nothing bounds total bytes, and there is no `Content-Length` check before the read.
**Scenario:** A TAXII/STIX endpoint, or an on-path server when the user configures a host, answers with a multi-gigabyte body and streams it during `dfs intel taxii`.
**Consequence:** The process allocates the body until the OS kills it — a lost run mid-acquisition, and in the frozen GUI build a process death with no verdict recorded. A slow-drip body holds the call open because no total deadline exists either.
**Fix:** Read in bounded chunks against a named ceiling (`_MAX_RESPONSE_BYTES`, e.g. 32 MiB for intel JSON), raise `HttpError` naming the cap when exceeded, and add a whole-exchange deadline.
**Verify:** `pytest tests/unit/test_core_http.py -k body_cap` — a fake connection whose `read(amt)` returns one byte forever must raise `HttpError` after the cap instead of hanging.
**Confidence:** high — both request paths read; `resp.read()` has no length argument at either site.

### [P2] SEC-5 · medium — Bound the number of archive members, not only their bytes
**Where:** `dfs/core/path_safety.py:140`
**Evidence:** `for info in archive.infolist():` writes one file per member under byte ceilings only (`MAX_EXTRACT_ENTRY_BYTES` 512 MiB, `MAX_EXTRACT_TOTAL_BYTES` 4 GiB). A directory or an empty file costs zero bytes against either budget.
**Scenario:** A crafted APK or device backup contains millions of empty files or empty directories; `dfs apk unpack` and every other `safe_extract_zip` caller iterates them all.
**Consequence:** The volume holding the case runs out of inodes (POSIX) or the run stalls for hours creating files while the byte budget reports plenty of room, leaving a partial extraction no verdict describes. Availability, not disclosure.
**Fix:** Add `MAX_EXTRACT_ENTRIES` (e.g. 100,000) checked before each member is written, raising `ValueError` that names the cap and the member — the same shape as the byte ceilings.
**Verify:** `pytest tests/unit/test_archive_extraction_limits.py -k member_count` — a zip of 100,001 empty entries with a lowered cap must raise `ValueError` naming the count.
**Confidence:** high — the loop and both ceilings were read; no cardinality check exists on the path.

### [P2] SEC-6 · low — Reject Windows device names and trailing dots in archive members
**Where:** `dfs/core/path_safety.py:49`
**Evidence:** `validate_archive_member` rejects absolute paths, drive letters, `..` components and empty parts, then `ensure_child_path` resolves the destination under the output directory. Nothing rejects the Windows device names (`CON`, `NUL`, `PRN`, `AUX`, `COM1`–`COM9`, `LPT1`–`LPT9`) or names ending in a dot or a space, which Win32 normalises at open time — after `resolve()` has accepted the path.
**Scenario:** An APK whose index contains `assets/NUL`, `assets/CON`, or the pair `assets/evidence` and `assets/evidence.` is unpacked on Windows.
**Consequence:** `NUL`/`CON` open the device instead of a file, so the member is reported as extracted while nothing is on disk, or bytes go to the console. `evidence` and `evidence.` resolve to one destination, so the second member overwrites the first while the result lists two paths — an extraction result that does not describe what it left.
**Fix:** In `validate_archive_member`, reject a component whose stem is a reserved device name (case-insensitive) and any component ending in `.` or a space, naming the component and the reason.
**Verify:** `pytest tests/unit/test_path_safety_phase4.py -k windows_names` — `validate_archive_member("assets/NUL")` and `("assets/x.")` must raise `ValueError`.
**Confidence:** high — every check the validator performs was read; no test covers Windows normalisation.

### [P3] SEC-7 · low — Create the HTTP cache key with its final mode, not `chmod` after
**Where:** `dfs/core/http.py:83`
**Evidence:** `path.write_bytes(key)` creates the file at 0644 under umask 022, and only the next line applies `os.chmod(path, 0o600)`.
**Scenario:** A second local account polls the cache directory while a `dfs intel` run creates the key for the first time on a multi-user host.
**Consequence:** The AES key that encrypts every cached response is readable in the gap and the file is long-lived, so one copy exposes everything the examiner has fetched.
**Fix:** `fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)`, then `os.write(fd, key)`; treat `FileExistsError` like the existing `path.exists()` branch.
**Verify:** `pytest tests/unit/test_core_http.py -k cache_key_mode` — monkeypatch `os.chmod` to raise and assert the key is still there with mode 0600.
**Confidence:** high — two adjacent lines, no other writer of that path.

### [P2] SEC-8 · low — Stream the unencrypted snapshot instead of reading it whole
**Where:** `dfs/modules/forensics/snapshot.py:111`
**Evidence:** `output_path.write_bytes(local_tar.read_bytes())` materialises the entire device tar in memory and then writes it; the encrypted branch already passes paths to the encryptor. `dfs/modules/credentials/fido2.py:167` records the same defect fixed by streaming, so the pattern is known and this site was missed.
**Scenario:** `dfs forensics snapshot --full` on a device whose `/data/data` is 6 GB with the default `encrypt=False`.
**Consequence:** ~6 GB peak memory (bytes object plus write buffer); `MemoryError` kills the run after the device-side archive was built and pulled, and the partial output may remain — a snapshot the case never records as failed.
**Fix:** `shutil.copyfile(local_tar, output_path)` (or a chunked loop), and unlink the partial file on failure so it cannot read as complete.
**Verify:** `pytest tests/unit/test_forensics_snapshot.py -k streams` — a large sparse temp tar with `tracemalloc` peak below a small multiple of the chunk size.
**Confidence:** high — one expression; the sibling branch already streams.

### Needs validation

| # | Hypothesis | Blocked at | Missing fact | Safe plan |
|---|---|---|---|---|
| NV-1 | A manifest title containing markup renders as rich text in the Manifest viewer's header label, which can then reference `file:` image URLs and display a local file inside the app | `kokertechdfs/ui/manifest_viewer.py:129` | Whether `QLabel`'s default `Qt::AutoText` treats this exact string as rich text in the shipped PySide6 build | Build the label offscreen with a manifest title containing an `<img src=file:…>` tag, assert `label.textFormat() == Qt.TextFormat.PlainText`, then set `Qt.TextFormat.PlainText` on every label fed from manifest values |
| NV-2 | A drip-feeding threat-intel server holds an exchange open indefinitely because `timeout_s` bounds each socket operation, not the whole call | `dfs/core/http.py:316` | The configured `timeout_s` default and whether any caller lowers it — both live in configuration defaults this pass did not read | Read the config defaults for `timeout_s`, then run a fake connection returning one byte per call with sub-timeout sleeps and assert the call aborts at a deadline |

**Considered and dropped:**
- Plugin loader "sandbox" bypass — already rejected in `AUDIT_Dfs_SECURITY_20261024-3`: a plugin is arbitrary user-chosen Python, so there is no boundary to defeat.
- Device-side interpolation in `su -c "ls -1 {glob}"` / `pm path {package}` — package names are validated (`_RE_ANDROID_PKG`) and the only actor is the device; SEC-1 is the case where the escape helper promises safety and does not deliver.
- Case bundle shipping files outside the case — refuted: `register_case_artifact` refuses an outside path by name before anything is hashed, and `export_case_bundle` re-runs the integrity report.
- Jinja `{{ embedded_css | safe }}` as HTML injection — `embedded_css` is the stylesheet constant injected by `render_html_report`, not evidence or manifest data; autoescape is on for the rest.
- `open_evidence_db` copying evidence to a temp directory — `tempfile.mkdtemp` is per-user and the copy is removed on `close`; the alternative (SQLite writing `-wal` beside the evidence) is the defect that was fixed.

## spec mode

**Scope:** the 20-commit diff `2d8ec5b..b63f255` (73 files) against the six archived 2026-10-21 track specs, plus the repo's own written rules in `AGENTS.md`, `conductor/workflow.md`, `conductor/tech-stack.md`, `conductor/tool_use_rules.md` and `docs/USER_MANUAL.md`. The two axes are reported side by side and are not ranked against each other.

### Standards

| Severity | Count |
|---|---|
| low | 3 |
| info | 2 |

### [P3] SPEC-1 · low — Tick the archived acceptance criteria, or move the open ones to limitations
**Where:** `conductor/archive/the_record_verdict_must_reach_every_surface_20261021/spec.md:50`; also `conductor/archive/the_audit_trail_shows_what_was_written_20261021/spec.md:50`, `conductor/archive/untrusted_inputs_must_be_bounded_20261021/spec.md:37`, `conductor/archive/text_mined_network_evidence_must_not_invent_hosts_20261021/spec.md:40`, `conductor/archive/passkey_pull_cleanup_leaves_device_copies_20261021/spec.md:33`
**Evidence:** every criterion still reads `- [ ]`, while the same track's `conductor/archive/the_record_verdict_must_reach_every_surface_20261021/metadata.json:4` says `"status": "completed",` and its plan carries a `## Closure record (2026-10-24)` stating each one was re-checked. Only `a_case_bundle_must_be_self_contained_20261021/spec.md` uses `[x]`; `conductor/workflow.md` says a plan's checkboxes are marked as tasks complete.
**Scenario:** a reader opens an archived track to learn which criteria were actually proven.
**Consequence:** a criterion the closure record exercised is indistinguishable from one quietly dropped, so a later regression cannot be diffed against the list.
**Fix:** tick the criteria the closure record verified and leave any genuinely open one unticked with a pointer to the plan's limitations section.
**Verify:** `grep -c '^- \[x\]' conductor/archive/*/spec.md` — non-zero only for the bundle track today.
**Confidence:** high — every archived spec's criteria list was counted.

### [P3] SPEC-2 · low — Rewrite the rulebook's track-scaffolding rule for the registry that exists
**Where:** `conductor/tool_use_rules.md:120`
**Evidence:** rule 8 is titled "``## 8. `scaffold_track.py` overwrites `tracks.md` when run repeatedly``" and tells the reader to check `grep -c '^## \[ \] Track:' conductor/tracks.md`. There is no `scripts/scaffold_track.py`, no `register_in_tracks_md()`, and no `## [ ] Track:` row format: `conductor/tracks/` holds no active track and `conductor/tracks.md` is a hand-maintained Markdown table.
**Scenario:** an agent told to scaffold several tracks follows rule 8, finds no script, and either hand-edits the table the rule warns against or invents a script with different behaviour.
**Consequence:** the guard against a lost track entry cannot be executed, and its verification command returns 0 for a file that may be missing every track — success while checking nothing.
**Fix:** state the real procedure — tracks are created by hand under `conductor/tracks/<slug>_<date>/`, the table in `tracks.md` is the registry, and the check is that every directory has a row and every row a directory.
**Verify:** `test -f scripts/scaffold_track.py; echo $?` — 1: the script the rule names does not exist.
**Confidence:** high — searched `scripts/` and the whole tree for the name.

### [P3] SPEC-3 · info — Say five executive-seal tests, or name them
**Where:** `CHANGELOG.md:48`
**Evidence:** `verdicts stay on the chain tab's badges. Pinned by six tests in` — the executive-seal work is pinned by five: `test_the_executive_seal_names_the_custody_chain`, `test_a_modified_artifact_is_an_invalid_chain_not_a_case_verdict`, `test_a_missing_artifact_is_an_unverified_chain`, `test_an_empty_inventory_claims_no_custody_verification`, `test_a_report_without_an_integrity_block_claims_no_custody_verdict`.
**Scenario:** a reader counts the tests named to judge how much of the five-state table is pinned.
**Consequence:** the release note overstates coverage of the change it describes by one, with no way to tell which state is unpinned.
**Fix:** say five, or replace the count with the five test names.
**Verify:** `./.venv/Scripts/python.exe -m pytest tests/unit/test_record_verdict_surfaces.py -k executive --collect-only -q`
**Confidence:** high — counted the tests in the module.

### [P3] SPEC-4 · low — Document `report integrity --check` in the shipped manual
**Where:** `docs/USER_MANUAL.md:950`
**Evidence:** the manual shows `dfs --cli report integrity --case-dir "/cases/CASE-2026-001"` and says the command "flags any discrepancies"; the `--check` flag with exit 0 / 1 / 2 and the advisory on stderr appears nowhere in `docs/`, and `docs/USER_MANUAL.md` is shipped inside the bundle as the Help / F1 surface.
**Scenario:** an examiner follows the manual to verify a case for handover and has no way to gate the step on a status.
**Consequence:** the one surface operators are told to read describes the command as informational, so the gating capability stays a changelog entry and the workaround it was added to remove persists.
**Fix:** add the `--check` invocation and its exit codes to the manual's integrity section, beside the existing command.
**Verify:** `grep -n -- '--check' docs/USER_MANUAL.md` — empty today.
**Confidence:** high — searched the manual for the flag.

### [P3] SPEC-5 · info — Quote the gate result the command produces today, or drop the transcript
**Where:** `conductor/tech-stack.md:8`; `AGENTS.md:108`
**Evidence:** `Last verified 2026-10-20 with the command above: 1718 passed,` and `2026-10-20 (1,718 passed, 1 skipped, 12 deselected)`. `scripts/check_python_floor.py` run on 2026-10-25 reports `2007 passed, 4 skipped, 12 deselected`, exit 0; the same stale figure is repeated at `conductor/tracks.md:179`.
**Scenario:** a reader compares the documented gate with a run of the command.
**Consequence:** a stale total plus a stale skip count makes silent deselection indistinguishable from suite growth, and every future re-quote inherits the drift.
**Fix:** record the 2026-10-25 figures beside their date, or keep only the command, which cannot go stale.
**Verify:** `./.venv/Scripts/python.exe scripts/check_python_floor.py -- -q`
**Confidence:** high — the gate was run this session and printed its own totals.

### Spec

| Severity | Count |
|---|---|
| medium | 1 |
| low | 3 |

### [P3] SPEC-6 · low — Classify every Python version the CI matrix proves
**Where:** `pyproject.toml:22`; `conductor/archive/add_ci_pipeline_across_python_rust_and_packaging_20261016/spec.md:77`
**Evidence:** the only version classifier is `"Programming Language :: Python :: 3.12",` beside `requires-python = ">=3.12"`, while `.github/workflows/ci.yml` runs `python-version: ["3.12", "3.13", "3.14"]` and the archived criterion is "- [ ] `requires-python` and the classifiers agree with what the matrix proves."
**Scenario:** a user on 3.13 or 3.14 reads the published metadata.
**Consequence:** the metadata understates the supported matrix by two versions, so packaging policy and dependency scanners built on classifiers disagree with what CI proves.
**Fix:** add the 3.13 and 3.14 classifiers the matrix already establishes.
**Verify:** `./.venv/Scripts/python.exe -c "import tomllib; print(tomllib.load(open('pyproject.toml','rb'))['project']['classifiers'])" | grep -c 'Python :: 3\.1[34]'`
**Confidence:** high — read `pyproject.toml` and the workflow matrix in full.

### [P3] SPEC-7 · low — State the DNS adjacency rule in the docstring the spec names
**Where:** `dfs/modules/network/_pcap_dns.py:165`; `conductor/archive/text_mined_network_evidence_must_not_invent_hosts_20261021/spec.md:42`
**Evidence:** `def extract_dns_records(texts: list[str]) -> list[dict[str, Any]]:` opens a docstring that says only `"""Return the mined DNS records, dropping the cap information."""`. The criterion requires that the adjacency rule "is stated in the `extract_dns_records` docstring"; the rule is actually in the module docstring and in `extract_dns_records_with_status` (line 125).
**Scenario:** a caller opens the function the specification names, reads one line, and edits the miner.
**Consequence:** the rule that prevents answering one query with another line's answer is invisible where the spec requires it, so a later change can reintroduce the defect while the criterion still reads as satisfied.
**Fix:** repeat the adjacency rule in the `extract_dns_records` docstring and note that the cap information is dropped there by design.
**Verify:** `./.venv/Scripts/python.exe -c "from dfs.modules.network._pcap_dns import extract_dns_records; print(extract_dns_records.__doc__)" | grep -i 'same line'`
**Confidence:** high — the docstring and the spec line were read together.

### [P2] SPEC-8 · low — Give `report integrity --check` one meaning for exit 1, or document both
**Where:** `dfs_headless_cli/report.py:464`; `conductor/archive/the_record_verdict_must_reach_every_surface_20261021/spec.md:56`; `conductor/tracks.md:41`
**Evidence:** `code = 0 if verdict == "verified" else 2 if verdict == "invalid" else 1` maps `empty` and `unknown` to 1. The spec names 1 for `unverified` only, while the archived verification record says the command exits `0 / 1 / 2 for verified / empty / invalid`.
**Scenario:** a pipeline gates on exit 1 meaning "the evidence is unverified" and receives 1 for a case with no artifacts, or for a verdict the code did not recognise.
**Consequence:** the caller goes looking for missing or external artifacts in a case that has none, or treats an unrecognised verdict as a checked failure — the gate is safe, the diagnosis is wrong.
**Fix:** decide the contract once — a distinct code for `empty`, or a documented "1 covers everything else" — and make the spec, the help text and `tracks.md` say the same thing.
**Verify:** `./.venv/Scripts/dfs.exe report integrity --case-dir <empty-case> --check; echo $?`
**Confidence:** high — code, spec and the tracks table were read together.

### [P2] SPEC-9 · medium — Show the case-record verdict in the executive report when there is no evidence chain
**Where:** `dfs/templates/executive_report.html:819`; `dfs/templates/executive_report.html:832`; `conductor/archive/the_record_verdict_must_reach_every_surface_20261021/spec.md:31`
**Evidence:** the executive template's only record badge sits inside `{% if evidence_chain and not evidence_chain.get('empty') %}` (line 819): `<span class="badge ...">Case record: {{ ec.record_status }}</span>` (line 832). The integrity seal reads `custody_chain_status` only, while the technical template renders both badges from `integrity.summary` with no dependence on inventory size (`dfs/templates/technical_report.html:232-237`). The track's goal is "- Every surface that reports a case's integrity reports the record verdict as well, under its own".
**Scenario:** render `executive_report.html` for a case with no registered artifacts whose store event chain was edited — `evidence_chain` is empty, so the chain card shows its empty state and the page contains no `Case record:` text anywhere.
**Consequence:** an examiner opening the executive report for an empty or newly created case cannot see that its audit trail no longer verifies, while the technical report for the same case prints `Case record: invalid` — the F-2 defect survives on this surface for the empty case, and the two templates disagree.
**Fix:** render the two verdict badges beside the executive seal from `integrity.summary`, as the technical template does, instead of only inside the non-empty evidence-chain card.
**Verify:** a test that renders the executive template with `integrity=case_integrity_report(<empty case with a deleted event>)` and asserts `Case record: invalid` is in the page; no test covers the empty case today.
**Confidence:** high — the template was read and the empty-case render inspected.

**Axis totals:** Standards — 5 findings, worst: SPEC-4 (the shipped manual never documents the gating flag). Spec — 4 findings, worst: SPEC-9 (the executive report hides a broken record for an empty case).

**Why nine, not ten:** nine requirements actually fail against the tree; the four remaining criteria in scope are met, and the file's `discarded` list records the eleven candidates refuted by reading the code, so a tenth would be padding.

## perf mode

**Scope:** `dfs/core/`, `dfs/modules/reporting/`, `dfs/modules/forensics/sqlite_analyzer.py` and the PySide6 result/manifest views; assumed input: 2,000–5,000 artifacts per case, 50,000 extracted rows, 4 GB SQLite evidence, 50–100 GB of evidence bytes. No timing was measured in this run — every finding below says what would settle it.

| Severity | Count |
|---|---|
| high | 1 |
| medium | 7 |
| low | 2 |

### [P1] PERF-1 · high — Hash evidence off the GUI thread in the manifest viewer
**Where:** `kokertechdfs/ui/manifest_viewer.py:88` (+`:110`)
**Evidence:** unmeasured. `self._load_data()` runs inside `__init__`, and `self._integrity = case_integrity_report(self._case_dir)` reaches `sha256_file` at `dfs/core/_case_reporting.py:187` before the dialog exists; nothing in this path hands the work to a thread. Input: a 20 GB dump.
**Scenario:** An examiner opens Manifest Viewer on a case holding a 20 GB dump on spinning disk.
**Consequence:** The dialog does not appear and the application is unresponsive for the whole SHA-256 read — minutes. The status bar already reads its record verdict on a worker for this reason.
**Fix:** Show the dialog immediately in a `checking…` integrity state, run `case_integrity_report` on a worker thread (the status-bar pattern), and fill the Integrity tab on completion; keep the existing `unavailable` path.
**Verify:** Offscreen GUI test: construct `ManifestViewer` for a case with a 2 GB artifact, assert construction returns in under 100 ms, then wait for the integrity state to leave `checking`.
**Confidence:** high — the constructor calls the hashing path directly; no worker is involved.

### [P1] PERF-2 · medium — Load the case manifest once per report, not four times
**Where:** `dfs/modules/reporting/context.py:68` (+`:70`, `:71`, `:74`)
**Evidence:** unmeasured. Line 68 `manifest = load_case_manifest(case_dir) if case_dir else None`; line 70 `summarize_case_manifest(case_dir)` loads it again; line 71 `case_evidence_inventory(case_dir)` again; line 74 `case_integrity_report(case_dir, _inventory=evidence_inventory)` again. Each load runs three `SELECT *` scans in `CaseStore.load_manifest` (`dfs/core/_case_store.py:776`). Input: a 2,000-artifact case.
**Scenario:** `dfs report generate` on a manifest holding 2,000 artifacts, 500 jobs and 50 runtime sessions.
**Consequence:** Four full manifest reconstructions before rendering, on the CLI's default report path; the cost grows with the case.
**Fix:** Reuse the manifest in hand — `summarize_case_manifest(case_dir, _manifest=manifest)`, `case_evidence_inventory(case_dir, artifacts=manifest.artifacts)`, `case_integrity_report(case_dir, _manifest=manifest, _inventory=evidence_inventory)`. Both `_manifest` parameters already exist.
**Verify:** Monkeypatch `dfs.modules.reporting.context.load_case_manifest` and `CaseStore.load_manifest`, call `build_report_context` on a seeded case, assert one load; fails today at four.
**Confidence:** high — the call graph was read line by line.

### [P1] PERF-3 · medium — Hash each artifact once per bundle export
**Where:** `dfs/core/_case_reporting.py:666` (+`:673`, `:517`, `:187`)
**Evidence:** unmeasured. Line 666 builds the integrity report (hashing every artifact at line 187); line 673 `generate_case_chain_of_custody(` then reaches line 517 `case_chain_of_custody_items(case_dir, artifacts=artifacts)` with no `_inventory`, so a second inventory hashes every artifact again. Inside `case_integrity_report` the same call passes `_inventory`; the export path does not. Input: 100 GB of registered evidence.
**Scenario:** `export_case_bundle` with `include_registered_artifacts` on.
**Consequence:** Every evidence byte is read twice before the zip is written: double the wall time, a second full read of write-once evidence, and a wider window for bytes to change between verdict and custody text.
**Fix:** Give `generate_case_chain_of_custody` an `_inventory` parameter and pass `integrity["artifacts"]` from `export_case_bundle`, as `case_integrity_report` already does internally.
**Verify:** Count `sha256_file` calls during `export_case_bundle` on a three-artifact case: 3 expected, 6 today.
**Confidence:** high — the second call is reachable only through the chain builder, which never receives the inventory.

### [P1] PERF-4 · medium — Cap the result grid before it builds a widget per cell
**Where:** `kokertechdfs/ui/result_view.py:450` (+`:499`)
**Evidence:** unmeasured. Line 450 `self._populate_table_grid(records)` receives every record and line 499 `item = QTableWidgetItem(cell_text)` runs per cell inside `for row_idx, record in enumerate(records)`; the same `set_result` path also expands the full payload into a tree model and a hex dump. Input: 50,000 rows × 8 columns.
**Scenario:** A browser-history or SMS extraction returning 50,000 rows.
**Consequence:** Up to 400,000 `QTableWidgetItem` objects on the UI thread after the action completes: seconds to minutes of freeze and hundreds of MB, exactly when the examiner expects results.
**Fix:** Render the first N rows (e.g. 2,000) with a `showing 2,000 of 50,000 — export for all rows` note, keeping the export on the full payload; or back the grid with a model that creates cells lazily.
**Verify:** Offscreen timing of `set_result` with 50,000 synthetic rows; assert the grid holds at most N rows and the call returns within a fixed budget.
**Confidence:** high — the population loop has no bound and runs on the UI thread.

### [P1] PERF-5 · medium — Make the SQLite deep check opt-in
**Where:** `dfs/modules/forensics/sqlite_analyzer.py:82` (+`:138`)
**Evidence:** unmeasured. Line 82 `f"SELECT COUNT(*) FROM {_quote_identifier(item.name)}"` runs per table — SQLite has no cheaper count, so each scans the table (up to `max_tables=200`) — and line 138 `integrity_check=_string_scalar(con, "PRAGMA integrity_check")` reads the whole database file to check every page. Input: a 4 GB `msgstore.db`.
**Scenario:** Routine `forensics sqlite` analysis of a 4 GB messaging database or a 2 GB browser history.
**Consequence:** A full-database read plus a full scan per table on the evidence sizes this tool targets — minutes with no progress output, which reads as a hang; the row counts are only displayed.
**Fix:** Run `PRAGMA integrity_check` only behind `--deep` (and report `not run` otherwise), and take row counts from `sqlite_stat1` when present, else mark them not computed.
**Verify:** Time `analyze_sqlite` on a 1 GB fixture with and without the pragma; assert the default path performs no full-database read and still returns tables and columns.
**Confidence:** high — both statements are unconditional in `analyze_sqlite`.

### [P2] PERF-6 · medium — Write the manifest without reloading it first
**Where:** `dfs/core/_case_store.py:520` (+`:659`, `:747`, `dfs/core/_case_artifacts.py:360`, `dfs_headless_cli/_extract_all.py:419`)
**Evidence:** unmeasured. `write_manifest_snapshot` lines 519-520 `if manifest is None: manifest = self.load_manifest()`; `persist_job` (line 659) and the runtime-session writer (line 747) call it with no manifest, so every job/session write reconstructs the case and rewrites `case_manifest.json`. Artifact registration passes a snapshot (line 590) but first loads the whole manifest for its conflict check (`_case_artifacts.py:360`), and `extract all` registers each output in a loop (`_extract_all.py:419`). Input: 2,000-artifact case, 11 outputs per run.
**Scenario:** `extract all` against a case already holding 2,000 artifacts.
**Consequence:** Each registration reconstructs ~2,000 artifacts from SQLite and rewrites the ~2 MB manifest, so bookkeeping cost is files × case size; the last file of a large pull is the slowest.
**Fix:** Load once and pass the manifest into `write_manifest_snapshot` in `persist_job`/the session writer, and give the registration loop a batch entry point that registers N files and writes one snapshot.
**Verify:** Time 200 sequential `register_case_artifact` calls into a 2,000-artifact case; count `write_json` calls (1 expected after the fix, 200 today).
**Confidence:** high — the `None` path is plain in the source and two writers take it.

### [P2] PERF-7 · medium — Cap the manifest viewer's artifact table
**Where:** `kokertechdfs/ui/manifest_viewer.py:346` (+`:353`)
**Evidence:** unmeasured. Lines 346-353 create seven `QTableWidgetItem` objects per artifact inside a loop over every artifact, with no row cap; the dialog has a filter box but materialises every row first. Input: 5,000 artifacts.
**Scenario:** Opening Manifest Viewer on a case with 5,000 registered artifacts.
**Consequence:** 35,000 Qt items constructed on the GUI thread before the tab renders: a multi-second freeze and tens of MB of widget state for rows the user has not filtered to.
**Fix:** Cap the initial fill (500 rows) with `showing 500 of N`, as the technical report caps its inventory at 100, or move the table to a `QAbstractTableModel`.
**Verify:** Time `_build_artifacts_tab` with a 5,000-artifact manifest; assert the fill touches at most 500 rows.
**Confidence:** high — one item per cell per artifact, no cap in the loop.

### [P2] PERF-8 · low — Fetch one job with one query
**Where:** `dfs/core/_case_store.py:663` (+`dfs/core/_case_jobs.py:292`, `:340`, `:393`)
**Evidence:** unmeasured. Line 663 `return next((job for job in self.load_manifest().jobs if job.job_id == job_id), None)` loads every artifact, job and session to return one job; `_case_jobs.py` calls it at the start of each job update. Input: 2,000-artifact case, a 40-step workflow.
**Scenario:** A 40-step workflow updates its job record per step.
**Consequence:** 40 full manifest reconstructions (three `SELECT *` scans each) to update one row per step; bookkeeping cost scales with evidence, not with jobs.
**Fix:** `SELECT * FROM jobs WHERE job_id = ?`, reconstruct steps from `steps_json`, leave the id counters untouched.
**Verify:** `timeit` `store.get_job(id)` on a 5,000-artifact store against the indexed query.
**Confidence:** high — the getter and its three call sites were read.

### [P3] PERF-9 · medium — Compare the record without re-serialising the whole manifest
**Where:** `dfs/core/_case_reporting.py:233`
**Evidence:** unmeasured. Line 233 `expected = json.loads(json.dumps(dataclasses.asdict(manifest), default=str))` builds a full dict copy of every artifact, job and session, dumps it to JSON and parses it back, then the same function reads and parses `case_manifest.json` for comparison. Input: a 5,000-artifact manifest, ~5 MB of JSON.
**Scenario:** Any integrity report — `report generate`, `report integrity --check`, a bundle export, the GUI viewer — on a large case.
**Consequence:** Three full serialisations plus a file parse per call to answer one boolean whose normal answer is `in_sync: true`; cost grows with the case.
**Fix:** Normalise the store manifest once into JSON-safe primitives (no dumps/loads round trip) and compare with the parsed file, or persist a digest of the snapshot and compare digests.
**Verify:** Time `case_integrity_report` on a seeded 5,000-artifact case before and after; assert the path no longer calls `json.dumps` on the manifest.
**Confidence:** high — both serialisations are unconditional in the function every integrity report calls.

### [P3] PERF-10 · low — Fetch one runtime session with one query
**Where:** `dfs/core/_case_store.py:754` (+`dfs/core/_case_runtime.py:299`, `:359`, `:401`)
**Evidence:** unmeasured. Lines 752-757 `def get_runtime_session(self, session_id)` returns `next((session for session in self.load_manifest().runtime_sessions ...))`, and `_case_runtime.py` calls it before each runtime-session mutation. Input: 5,000-artifact case.
**Scenario:** Adding a script to a runtime session on a large case.
**Consequence:** Every runtime metadata write reconstructs the entire case to find one session row; cost scales with evidence size, not with sessions.
**Fix:** `SELECT * FROM runtime_sessions WHERE session_id = ?` with the same reconstruction `load_manifest` uses.
**Verify:** `timeit` the getter on a 5,000-artifact store against the indexed query.
**Confidence:** high — the generator and its call sites were read.

**Considered and dropped:**
- Read the event chain once per bundle export — real duplicate read, but the same export path is already covered by PERF-3 and a second finding on it would count one root cause twice.
- Hash the inventory in parallel — the serial loop is certain but the wall-time gain depends on disk and core count and was not measured; medium confidence cannot carry a perf finding.

## ui mode

**Scope:** the PySide6 surfaces in `kokertechdfs/ui/` — main window, module window, result view, triage wizard, job monitor, manifest viewer, device panel, status bar, export dialog — plus the states `tests/gui/` pins. Static review only: **no window was opened**, so visual judgement, on-screen contrast, screen-reader output and real input latency were not judged.

| Severity | Count |
|---|---|
| high | 1 |
| medium | 9 |
| low | 0 |

### [P1] UI-1 · high — Report the triage outcome from the stage results, not a fixed success
**Where:** `kokertechdfs/ui/triage_wizard.py:350`
**Evidence:** `_on_all_completed` unconditionally sets `self._status_label.setText("✅ Rapid triage completed.")`, fills the progress bar to 100 and enables the export button. The `results["stages"][id]["ok"]` values it receives are never read, and `_TriageWorker.run` emits `allCompleted` even after breaking out on cancel.
**Scenario:** Run rapid triage against a disconnected or unauthorized device (every stage fails), or press Close during the first stage.
**Consequence:** The operator is told the acquisition completed and a `triage_summary_<serial>.json` is written into the case; the only trace of failure is log lines that are cleared on the next Start.
**Fix:** Count `ok=False` and unreached stages and render the outcome from them — success only when every selected stage succeeded, otherwise a warning naming the failed stages.
**Verify:** `tests/gui/test_triage_wizard.py` (new): drive `_on_all_completed` with an all-failed result and assert the status text is not "✅ Rapid triage completed."
**Confidence:** high — the handler receives the consolidated dict and reads no stage flag.

### [P1] UI-2 · medium — Stop the acquisition when the triage dialog is closed
**Where:** `kokertechdfs/ui/triage_wizard.py:382`
**Evidence:** `_on_close_clicked` calls `self._worker.cancel()` then `self._worker.wait(1500)`, but the worker checks `_is_cancelled` only between stages (`:143`); the dialog defines no `closeEvent`, so the title-bar X rejects it without cancelling or waiting.
**Scenario:** Close the wizard while `device.info` or `credentials.wifi` is running (a round trip that routinely exceeds 1.5 s), with Close or with X.
**Consequence:** The acquisition keeps running after the operator believes it stopped and still writes `triage_summary_<serial>.json` into the case — the device is touched after a cancel.
**Fix:** Check the cancel flag before each engine call, add a `closeEvent`/`reject` override that cancels and waits, and disconnect the worker from a closed dialog.
**Verify:** `tests/gui/test_triage_wizard.py` (new): close during a sleeping callback and assert no further call and no summary file.
**Confidence:** high — cancel is a flag checked only at the top of the stage loop.

### [P2] UI-3 · medium — Register the triage summary it writes into the case
**Where:** `kokertechdfs/ui/triage_wizard.py:360`
**Evidence:** `out_file = Path(self._case_dir) / f"triage_summary_{self._serial}.json"`, then `out_file.write_text(...)` and `self._append_log("INFO", f"Auto-saved triage report to case: {out_file.name}")`; nothing registers it.
**Scenario:** Run rapid triage against an active case, then export a bundle or open the manifest viewer.
**Consequence:** The dialog says the report was saved, but the file is absent from `case_manifest.json`, the integrity check and every bundle — a shipped case that silently omits it.
**Fix:** Write the summary through `register_case_artifact` (category `triage-summary`, source `gui.triage`), and report a registration failure instead of logging success.
**Verify:** `tests/gui/test_triage_wizard.py` (new): assert the file appears in the case manifest's artifacts.
**Confidence:** high — the write path is a bare `write_text` with no registration call.

### [P1] UI-4 · medium — Key the authorization record to the action that ran, not the current selection
**Where:** `kokertechdfs/ui/module_window.py:561`
**Evidence:** `_on_result` gates the record on `if self._current_action is not None and self._current_action.get("confirm"):`, while the action id comes from the finished job's `action_id`; `_current_action` follows the list selection, which stays clickable during a run.
**Scenario:** Run a confirm-gated exploit action, then select a non-confirm action before it finishes.
**Consequence:** The gated action's authorization record is never written, so the audit trail shows a live exploitation with no authorization line, and the UI shows no error for it.
**Fix:** Capture the dispatched action dict (on the job or through the scheduler signal) and use that for the confirm check and the record.
**Verify:** `tests/gui/test_module_window_auth_record.py`: change the selection mid-run and assert the record names the dispatched action.
**Confidence:** high — condition reads live selection, id comes from the finished signal.

### [P2] UI-5 · medium — Make the result filter filter what the view actually shows
**Where:** `kokertechdfs/ui/result_view.py:249`
**Evidence:** The tooltip promises "Instantly filter rows in table or tree view", but `_on_filter_changed` loops only `for row in range(self.data_table.rowCount())` and calls `setRowHidden`; the `QStandardItemModel` of the tree is untouched, and `show_result` selects the tree by default (`self._tree_stack.setCurrentIndex(1)`).
**Scenario:** Run any action returning nested data, keep the default Tree View, type a term that is present.
**Consequence:** Nothing changes on screen, so the operator concludes the result lacks the term or the search is broken; the table view of the same result does filter.
**Fix:** Filter the tree model too, or say the filter applies to the table view and switch views when the user types.
**Verify:** `tests/gui/test_result_view_payloads.py`: populate a nested result, type a term, assert non-matching tree rows are hidden.
**Confidence:** high — one handler, one loop, table rows only.

### [P2] UI-6 · medium — Tie each job row to its own run, not to its action id
**Where:** `kokertechdfs/ui/main_window.py:833`
**Evidence:** `self._active_job_map[action_id] = job_id` keys by action, and `_on_job_finished` pops with `self._active_job_map.pop(action_id, action_id)`; the fallback pops the action id, which matches no monitor row.
**Scenario:** Two windows whose actions share an id run `device.info` at the same time.
**Consequence:** The second start overwrites the first's job id; the first result marks the second row completed and the second finds nothing, leaving one row RUNNING with a duration that keeps counting.
**Fix:** Carry a unique run id from the module window through `action_started`/`action_finished` (or key by window plus action).
**Verify:** `tests/gui/test_gui_enhancements.py`: register two runs with one action id and assert both rows reach a terminal state.
**Confidence:** high — the map is keyed by action id and popped on the first finish.

### [P2] UI-7 · medium — Run device quick actions off the GUI thread
**Where:** `kokertechdfs/ui/main_window.py:900`
**Evidence:** `_handle_device_quick_action` executes `res = self._callback("device.screenshot", {"serial": serial, "output_path": out_path})` inside the button's slot; module actions go through `WorkerScheduler` (`kokertechdfs/workers.py`), so this is the one action path on the event-loop thread.
**Scenario:** Click Shot or Logcat with a device attached, or one that has just gone unauthorized.
**Consequence:** The window, the device poller's updates and the job monitor freeze until ADB returns — seconds of "not responding" with no busy indicator.
**Fix:** Send quick actions through the same scheduler/worker lane as module actions and set the busy indicator.
**Verify:** `tests/gui/test_gui_enhancements.py`: with a blocking callback, assert a `QTimer` still fires while the action is pending.
**Confidence:** high — the slot calls the engine callback directly.

### [P1] UI-8 · medium — Show the case-record verdict in the manifest viewer's integrity tab
**Where:** `kokertechdfs/ui/manifest_viewer.py:493`
**Evidence:** The summary rows are verified/modified/missing/unreadable/unsupported/total plus `("Custody Chain", self._integrity.get("custody_chain", {}).get("verification", {}).get("status", "unknown"))`. `summary['custody_chain_status']` and `summary['case_record_status']` are read nowhere in the dialog.
**Scenario:** Open the viewer on a case whose store lost an event row while the artifact bytes are intact.
**Consequence:** The tab shows zero modified/missing and Custody Chain "verified" (the entry-hash verdict) and says nothing about the broken record — the examiner concludes the case is clean.
**Fix:** Add "Custody chain" and "Case record" rows from `integrity.summary`, with the report's verdict vocabulary, and label the entry-hash value separately.
**Verify:** `tests/gui/test_manifest_viewer_integrity.py`: custody verified plus `case_record_status: invalid` must render "Case record" / "invalid".
**Confidence:** high — `case_record_status` never appears in the file.

### [P2] UI-9 · medium — Say the manifest is unreadable instead of rendering an empty case
**Where:** `kokertechdfs/ui/manifest_viewer.py:100`
**Evidence:** `except (json.JSONDecodeError, OSError): self._manifest = {}` leaves no error state, so the Artifacts tab shows "No artifacts in this case." and the Jobs tab "No jobs have been executed in this case."
**Scenario:** Open the viewer on a `case_manifest.json` truncated by an interrupted write, or unreadable.
**Consequence:** A failure rendered as an empty success: the header reads "Unknown" and both inventory tabs assert emptiness, contradicting the Integrity tab.
**Fix:** Record a `manifest_error` and render "Manifest unreadable: <reason>" in the Artifacts and Jobs tabs instead of the empty-state labels.
**Verify:** `tests/gui/test_manifest_viewer.py`: invalid JSON must show the unreadable notice, not "No artifacts".
**Confidence:** high — the parse failure is swallowed into the same `{}` the not-loaded path uses.

### [P2] UI-10 · medium — Confirm a reboot before the panel sends it
**Where:** `kokertechdfs/ui/device_panel.py:286`
**Evidence:** `reboot_bootloader = menu.addAction("Reboot to Bootloader")`, and on selection `self.quickActionTriggered.emit("reboot_bootloader", self._selected_serial)` — no `QMessageBox.question`, while `_enter_demo_mode` in the same file asks before a reversible change.
**Scenario:** Pick Reboot to Bootloader (or press Enter on it) during an acquisition.
**Consequence:** The device drops into bootloader immediately, aborting any running pull or triage, with no warning and no way back from the GUI; the equivalent module action is confirm-gated.
**Fix:** Ask for confirmation naming the device and target mode before emitting.
**Verify:** `tests/gui/test_device_panel.py`: click the reboot action and assert no signal until confirmation is accepted.
**Confidence:** high — the menu selection emits directly.

**Not judged (static review):** visual judgement, on-screen contrast, screen-reader output, timing.

**Considered and dropped:**
- Keep the Run button disabled while the device requirement is unmet (`module_window.py:537`) — real but low: the result is an error banner, not a wrong forensic outcome; worth folding into the module-window track.
- Clear the parameter form when the filter empties the action list (`module_window.py:348`) — low: stale form values are cosmetic beside the ten above and can fold into `track_slug: stale_form_after_empty_filter` if picked up.

## release mode

**Scope:** the artifacts this repository ships (wheel, sdist, `dist/kokertechdfs` bundle) and the machinery that produces them — `.github/workflows/ci.yml`, `pyproject.toml`, `uv.lock`, the two PyInstaller specs, `scripts/check_footprint.py`, `scripts/check_python_floor.py`, the versioning and changelog files. Reviewed at `b63f255`, worktree clean, version 1.2.0.

| Severity | Count |
|---|---|
| high | 2 |
| medium | 4 |
| low | 4 |

### [P1] REL-1 · high — Bundle the lazy CLI groups in the engine-only spec too
**Where:** `packaging/dfs.spec:92`
**Evidence:** `dfs.spec` ends its hidden-import list at `'dfs.dfs_core',` with no CLI command modules, while the root group resolves every subcommand with `return getattr(importlib.import_module(entry.module), entry.attribute)` at `dfs_headless_cli/main.py:140`. `packaging/kokertechdfs.spec:58` was fixed on 2026-10-25 by importing `_LAZY_COMMANDS` and appending all 20 modules; the engine-only spec still carries the pre-fix list.
**Scenario:** run the documented `pyinstaller packaging/dfs.spec`, then `dist/dfs/dfs.exe report generate --case-dir <case>`.
**Consequence:** the engine-only distributable — a shipping path named in `conductor/tech-stack.md:91-92` — answers `--version` and `--help`, then dies with `ModuleNotFoundError: No module named 'dfs_headless_cli.report'` on the first command a user runs. That failure was reproduced against the GUI bundle the same day.
**Fix:** give `dfs.spec` the same treatment as `kokertechdfs.spec` — import `_LAZY_COMMANDS` from `dfs_headless_cli.main` and append `{entry.module for entry in _LAZY_COMMANDS.values()}` — so one registration point serves both specs.
**Verify:** extend `tests/unit/test_packaging_specs.py` to assert `dfs.spec` covers every module in `_LAZY_COMMANDS`, then `pyinstaller packaging/dfs.spec && dist/dfs/dfs.exe report generate --help` (exit 0).
**Confidence:** high — the missing modules are exactly the ones resolved through `importlib`, and the sibling spec failed this way when built and run on 2026-10-25.

### [P1] REL-2 · high — Build and start the frozen bundle in CI
**Where:** `.github/workflows/ci.yml:42`
**Evidence:** `jobs:` declares exactly `python`, `rust`, `windows` and `packaging`; none runs `pyinstaller packaging/*.spec`, and the `uv build` steps only produce a wheel and sdist. The spec documents its build as a manual command (`packaging/kokertechdfs.spec:12`), and the only test over the specs (`tests/unit/test_packaging_specs.py:24`) checks the docs guard, not that a frozen entry point runs.
**Scenario:** a change to CLI registration, a new optional import, or a PyInstaller version bump lands; every CI job is green.
**Consequence:** the artifact the project actually ships is never built, started or gated. The `ModuleNotFoundError` that shipped in the rebuilt bundle was found only by running it by hand; CI reported the same commit green.
**Fix:** add a Windows packaging job that runs both specs, asserts each frozen executable answers a trivial command (`dfs.exe --version`; `KokertechDFS.exe` import smoke offscreen), and uploads the bundle as an artifact.
**Verify:** the new job fails on `cfc9e38~1` (the pre-fix spec) and passes on `b63f255`; `dist/dfs/dfs.exe --version` exits 0 inside it.
**Confidence:** high — every job was enumerated and the workflows grepped for `pyinstaller`: no job builds either spec.

### [P2] REL-3 · medium — Run cargo with `--locked` so the committed lockfile pins the build
**Where:** `.github/workflows/ci.yml:168`
**Evidence:** `run: cargo clippy --workspace --all-targets -- -D warnings` and `run: cargo test --workspace` (line 171) run without `--locked`, while `Cargo.lock` is committed at the repository root.
**Scenario:** a pull request adds a dependency or bumps a constraint and does not commit the regenerated `Cargo.lock`; CI resolves a fresh graph, passes, and the stale lock is merged.
**Consequence:** the lockfile a reviewer read is not the graph CI tested or maturin compiled. A later `cargo build --locked` on a clean checkout fails, and a release can ship a native extension built from versions nobody chose.
**Fix:** pass `--locked` to the clippy, test and deny steps.
**Verify:** add a dependency to `dfs-core/Cargo.toml` without updating the lock: the rust job fails with "the lock file needs to be updated but --locked was passed" and passes once the lock is committed.
**Confidence:** high — every cargo step in the rust job was read.

### [P2] REL-4 · medium — Produce a checksummed release artifact from a tag
**Where:** `.github/workflows/ci.yml:22`
**Evidence:** `on:` covers only `push:`, `pull_request:` and `workflow_dispatch:`. The two `uv build` steps (lines 202, 275) leave their output on the runner: the only uploaded artifacts are the bandit report and `coverage.xml`, and no step writes a checksum, signs the executables, or attaches anything to a release.
**Scenario:** cutting 1.3.0 — a maintainer builds on their own machine and uploads by hand, or points users at the source tree.
**Consequence:** there is no immutable artifact a user can verify and no way to tell a downloaded bundle from a locally modified one; rollback is "rebuild the previous tag by hand", never exercised. For a forensics tool whose reports are meant to be defensible, the binary has no provenance at all.
**Fix:** add a tag-triggered job that runs the same gates, builds wheel, sdist and bundle, writes `SHA256SUMS`, and uploads them as immutable release assets.
**Verify:** pushing a `v*` tag produces a release whose `SHA256SUMS` matches a fresh download.
**Confidence:** high — triggers and every job were read.

### [P2] REL-5 · medium — Install the built wheel and run its entry point
**Where:** `.github/workflows/ci.yml:202`
**Evidence:** `run: uv build` (line 202 windows, line 275 packaging) is followed only by `scripts/check_footprint.py --check-artifacts dist/`; nothing runs `pip install dist/*.whl` or invokes the installed `dfs` script.
**Scenario:** a packaging change drops `dfs_headless_cli` from `[tool.maturin].python-packages`, or the `[project.scripts]` entry point stops resolving; the wheel is built and inspected but never executed.
**Consequence:** a wheel that installs without its CLI package, or whose `dfs` entry point raises on import, passes every gate and reaches users as an ImportError.
**Fix:** after `uv build`, create a throwaway venv, install the wheel from `dist/`, run `dfs --version` and one case command, and fail on any non-zero exit.
**Verify:** removing `dfs_headless_cli` from `python-packages` makes the new step fail; restoring it makes it pass.
**Confidence:** high — both build steps and their successors were read.

### [P2] REL-6 · medium — Declare the engine as a dependency of the GUI package
**Where:** `kokertechdfs/pyproject.toml:15`
**Evidence:** `dependencies = [` is followed by a single entry, `"PySide6>=6.6"`. The console script is `kokertechdfs = "kokertechdfs.launcher:main"`, and the package imports the engine at module scope (`from dfs.core.console import NO_CONSOLE_FLAG` at `kokertechdfs/exports.py:47`).
**Scenario:** `pip install kokertechdfs` in a clean environment, then `kokertechdfs`.
**Consequence:** the GUI starts and immediately fails with `ModuleNotFoundError: No module named 'dfs'`. Anyone distributing the GUI as a Python package ships a product that cannot run, and the PyInstaller bundle hides it from CI.
**Fix:** add `dfs==<same version>` to the GUI package's dependencies, or declare the package not independently installable and stop publishing its metadata.
**Verify:** `python -m venv /tmp/g && /tmp/g/bin/pip install ./kokertechdfs && /tmp/g/bin/kokertechdfs --version` exits 0.
**Confidence:** high — the dependency table and the module-level engine imports were both read.

### [P3] REL-7 · low — Name the setup step when the engine is missing
**Where:** `packaging/kokertechdfs.spec:58`
**Evidence:** `from dfs_headless_cli.main import _LAZY_COMMANDS as _LAZY_CLI_COMMANDS` runs at spec-evaluation time, unguarded. The docs guard a few lines below raises `RuntimeError` naming the command to run; this import raises a bare `ModuleNotFoundError` from inside PyInstaller.
**Scenario:** a maintainer clones the repository and runs `pyinstaller packaging/kokertechdfs.spec` before `uv sync`.
**Consequence:** the build stops with `ModuleNotFoundError: No module named 'dfs_headless_cli'` and a PyInstaller traceback that names neither the missing step nor the environment the spec expects — the failure the docs guard exists to prevent.
**Fix:** wrap the import in `try/except ImportError` and raise `RuntimeError` naming the environment setup command, matching the docs guard's pattern.
**Verify:** without the engine, the build prints the setup sentence and exits non-zero; with the engine installed it builds.
**Confidence:** high — the import and the neighbouring guard were compared.

### [P3] REL-8 · low — Keep the 80% coverage floor in the config, not only in the CI command
**Where:** `pyproject.toml:90`
**Evidence:** `[tool.coverage.report]` sets `skip_covered`, `show_missing` and `exclude_lines` but no `fail_under`, while the floor exists only as `--cov-fail-under=80` in the CI pytest step (`.github/workflows/ci.yml:144`).
**Scenario:** a contributor runs the coverage command locally, or someone edits the CI command and drops the flag.
**Consequence:** the threshold is invisible to every runner except that one command line: local runs report a number that never fails, and any other consumer of the coverage config has no floor at all.
**Fix:** set `fail_under = 80` under `[tool.coverage.report]` and drop the duplicated flag from CI.
**Verify:** a run at 79% coverage exits non-zero locally, and the CI step still fails at the same point without the inline flag.
**Confidence:** high — the config and the CI flag were read.

### [P3] REL-9 · low — Stop the bundle build deleting unrelated `dist/` artifacts
**Where:** `packaging/clean_dist.py:52`
**Evidence:** `shutil.rmtree(target)` runs for the whole `dist/` directory on every spec build, and `packaging/kokertechdfs.spec:90` calls it before analysis. The CI packaging job builds the wheel and sdist into that same `dist/` and then inspects them with `--check-artifacts dist/`.
**Scenario:** a release engineer runs `uv build` (wheel and sdist in `dist/`) and then `pyinstaller packaging/kokertechdfs.spec` in the same checkout.
**Consequence:** the release wheels and sdist just built are deleted without asking, and the only notice is a `clean-dist: removed …` line in a long PyInstaller log; a release assembled from `dist/` afterwards can ship an older or partial set.
**Fix:** clean only the spec's own output (`dist/kokertechdfs`), or refuse to wipe a `dist/` holding wheels or sdists unless `--force` is passed.
**Verify:** `uv build && pyinstaller packaging/kokertechdfs.spec` leaves `dist/*.whl` and `dist/*.tar.gz` in place while the bundle is still rebuilt from scratch.
**Confidence:** medium — the deletion is unconditional and prints what it removed, so the loss is visible only if that log line is read.

### [P3] REL-10 · low — Budget the size of the delivered bundle, not just the source tree
**Where:** `scripts/check_footprint.py:48`
**Evidence:** the only size ceiling is `MAX_SOURCE_BYTES = 40 * 1024 * 1024` for the source footprint, and `"dist"` is listed in `LOCAL_ONLY_DIRS` (line 93), so the delivered bundle is excluded from every budget; `--check-artifacts` scans built artifacts for forbidden members, not for growth.
**Scenario:** PySide6, the bundled docs tree or an accidentally included dependency tree grows the onedir bundle; CI stays green because nothing measures it.
**Consequence:** the artifact users download can grow without limit or a decision — the same "nobody can tell what is in the box" problem the source budget was added to prevent, unmeasured for the thing that ships.
**Fix:** record `du -sb dist/kokertechdfs` in the build job and fail above a stated ceiling, using the same allowlist pattern as the source budget.
**Verify:** `du -sb dist/kokertechdfs` against the ceiling; adding 100 MB of fixtures to the spec fails the new check.
**Confidence:** medium — the budget's scope is clear from the code, but the bundle's current size was not measured in this pass.

**Gate:** ship with conditions — build and start both frozen bundles in CI (REL-2) and fix the engine-only spec (REL-1) first; the rest can ship as scheduled work.
**Not checked:** branch protection and required checks (they live in GitHub, not in the tree); the current bundle size (no measurement possible in this pass); a fresh `pyinstaller packaging/dfs.spec` run after the proposed fix.

**Considered and dropped:**
- Delete the PyInstaller spike script (`packaging/hello_kokertechdfs.py`) — dead code with no behavioural consequence; cleanup, not a gate.
- Classify every Python version the project tests — the same defect is reported once, in spec mode (`pyproject.toml:22`), rather than counted twice across modes.

## Coverage

| Area | Files | Treatment |
|---|---|---|
| whole tree (sweep) | 3,429 profiled, 703 tier-1 | inventory + mechanical signals |
| `dfs/core/` | case store, artifacts, reporting, http, sqlite, path safety | full read of cited files |
| `dfs/modules/` | reporting, extraction, forensics, intelligence, crypto_wallet, credentials | cited files read in full |
| `dfs/templates/` | both HTML templates | read in full |
| `kokertechdfs/` | main window, module window, result view, triage wizard, manifest viewer, device panel | cited widgets read in full; no window opened |
| `packaging/`, `.github/workflows/`, manifests | both specs, `ci.yml`, `pyproject.toml`, locks | read in full |
| tests | `tests/unit/`, `tests/gui/` | read where a finding claims no test covers it |

Not read: `conductor/archive/` (history), `.agents/` (tooling), `_audit5/` and `dist/` (build output and scratch), `dfs-core/src/*.rs` beyond the FFI surface, and every file the sweep classified as generated.

## Method and limits

- Sweep: `audit_sweep.py`, 3,429 files profiled, 491 MB.
- Reading: seven mode passes, each by an agent that did not see the others' findings; the coordinator read the cited code for the highest-severity findings.
- Verification: 13 citations re-read by hand before the report was written, and each matched the claim. The completed report passes the mechanical checker (`check_citations.py`: 136 citations resolved, 67 finding blocks, 0 errors) after the ambiguous basenames it first flagged were replaced with full paths.
- Not run: every `Verify:` line is a command, not a result — no test, build or device run was made for this audit, so no finding is proven fixed by it.
- No window was opened, so the ui section's visual, contrast and screen-reader claims are static-review only. No device or live endpoint was touched. CI has never run in this repository (there is no remote), which is itself one of the release findings.

## The one thing

REL-2: build and start both frozen bundles in CI. The `ModuleNotFoundError` that shipped in the rebuilt `dfs.exe` was found only by running it by hand, and REL-1 says the other spec still has the same defect — a gate that starts the artifact would have caught both before anyone used it.

Verdict: ship with conditions — REL-1 and REL-2 before the next bundle; UI-1, PERF-1, SEC-1 to SEC-3 and DIFF-2 to DIFF-5 next.
Not checked: the `verify` commands, the mechanical citation check, a real GUI session, and any live device.
