# Audit: Dfs — repo — 2026-10-24

**Scope:** `C:/Projects/Dfs` (project root). Excluded: `.venv`, `.venv-312`, `target`,
`dfs-core/fuzz/target`, `build`, `dist`, every `__pycache__` and cache directory — the
sweep confirmed each is generated output, not authored source. `conductor/archive/`
was read only for history where a finding needed it.
**Source ref:** `1245cfd` on `main`; worktree **dirty** — 46 files changed
(+1,326 / −328), the pass that implements the 2026-10-23 audit. Findings are stated
against that worktree.
**Load assumed:** one examiner on one workstation, analysing one case at a time, with
device data and archives treated as untrusted input. Nothing here is a server.
**Method:** sweep (`audit_sweep.py`, 1,877 files / 95.9 MB) → full read of the 26
changed source files and the modules they touch → six delegated search passes
(security sinks, failure-as-empty, performance, tests/release, Rust, GUI) →
targeted execution of the two candidates that could be run → independent
re-read of every survivor → `check_citations.py`.

## Executive summary

| Severity | Count |
|---|---|
| critical | 0 |
| high | 0 |
| medium | 4 |
| low | 8 |
| info | 0 |

**Recommendation:** fix finding 1 before anything ships — it is a red gate today;
then the three integrity mediums, then the low items.
**Coverage:** 31 changed source files read in full, 60 files read around their
claims, 1,600 covered by mechanical signals only.
**Confidence:** high for the read scope, medium overall — no device and no Linux
capture tooling were available, so the two WiFi/ADB runtime claims are static only.

## What this project does

KokertechDFS is an offline Android forensics engine: a Python engine (`dfs/`) with a
Rust extension (`dfs-core/`) for parsing and crypto, a Click CLI, a PySide6 desktop
GUI and a Rust TUI. It pulls evidence from a device, parses databases and archives,
records a chain of custody, and produces reports. Its central promise is that a
**failed acquisition is never reported as absent evidence** — most findings below are
places where that promise still leaks.

## Findings

### [P1] The fuzz corpus embeds the generating host's network identity, so its own guard fails everywhere else — `scripts/gen_fuzz_corpus.py:211`

- **Axis:** standards (generated artifacts), release gate
- **Verdict:** confirmed
- **Evidence:** `_packets()` builds every frame as `Ether()/IP(...)` with no
  addresses, so scapy fills both Ethernet fields from the host. Measured on this
  machine: a fresh build emits Ethernet `dst aa:d6:9d:60:e0:aa`, `src
  9c:da:3e:9b:fa:ff` (this host's adapter), while the committed
  `dfs-core/fuzz/corpus/pcap_analyze/pcap_classic_dns_only.bin` (bytes 40–51) carries `dst
  6e:7f:d9:64:98:d3` with the same `src`. `pytest
  tests/unit/test_fuzz_corpus_drift.py` fails 2 tests, exit 1, naming six pcap
  seeds that differ at identical lengths.
- **Scenario:** any checkout that is not the machine and network state that
  generated the corpus runs the suite. That includes CI, which has therefore never
  been able to pass this guard.
- **Consequence:** the one check that proves the committed corpus is the bytes the
  generator produces is red, so a hand-edited seed is now indistinguishable from a
  stale one. The corpus also commits a hardware MAC address (the Ethernet source)
  into the tree and its history.
- **Fix:** pin both fields — `Ether(src="02:00:00:00:00:01", dst="02:00:00:00:00:02")`
  in every frame — regenerate the corpus with the script (rule 6: the script is the
  source of truth), and make the generator refuse to emit a frame whose source is
  `get_if_hwaddr(conf.iface)`.
- **Verify:** `python scripts/gen_fuzz_corpus.py --check` exits 0 on a second
  machine, and `pytest tests/unit/test_fuzz_corpus_drift.py` passes there.
- **Priority:** P1 · **Confidence:** high — both address fields printed and the
  failure reproduced twice.
- **Fingerprint:** `b554e4f3`

### [P2] A keystore database that cannot be read is reported as a device with no keys — `dfs/modules/credentials/_keystore_inventory.py:85`

- **Axis:** correctness, security (evidence integrity)
- **Verdict:** confirmed
- **Evidence:** `parse_keystore2_sqlite` ends with `except Exception: return []`. The
  caller (`dfs/modules/credentials/keystore.py:54`) cannot tell that apart from a
  database with an empty `keyentry` table, and on any other outcome it builds an
  inventory whose `key_entries` is simply empty.
- **Scenario:** a pulled `keystore2.sqlite` that is truncated, half-written, or has a
  page size this SQLite build refuses. Executed: a file consisting of the SQLite
  header plus 200 zero bytes returns `[]` with no exception and no record.
- **Consequence:** the examiner reads "0 hardware-backed keys" as a fact about the
  device. That is the exact failure mode the passkey parser was changed to stop one
  file earlier in this same change (`_passkey_exports.py` records the failure).
- **Fix:** give the parser an optional `AcquisitionLog` (the shape
  `parse_passkeys_from_sqlite` already uses) and add an `acquisitions` field to
  `KeystoreInventory`, so a read failure travels to the caller instead of becoming an
  empty list.
- **Verify:** a test that writes a corrupt database, calls the parser with a log, and
  asserts `log.entries` is non-empty and the status is not `empty`.
- **Priority:** P2 · **Confidence:** high — reproduced.
- **Fingerprint:** `1f8935e1`

### [P2] Case integrity that could not be computed renders as a clean, all-zero tab — `kokertechdfs/ui/manifest_viewer.py:101`

- **Axis:** correctness, UI
- **Verdict:** confirmed
- **Evidence:** `_load_data` wraps `case_integrity_report(...)` in `except Exception:
  self._integrity = {}`. `_build_integrity_tab` then reads
  `summary.get("verified_count", 0)` and friends (`manifest_viewer.py:466`), so every
  metric renders as `0` and the custody chain as `unknown`.
- **Scenario:** the case directory is on a network share, or the manifest is
  half-written, and `case_integrity_report` raises. The viewer opens on a tab that
  says Verified 0 / Modified 0 / Missing 0 / Unreadable 0.
- **Consequence:** "zero modified, zero missing" is the strongest possible statement
  that the evidence is intact, produced by the branch that knows nothing. An examiner
  signing off on that tab is signing off on a computation that never ran.
- **Fix:** keep three states — `ok` with a report, `unavailable` with the exception
  text, and "case not loaded". Render the second as a warning line and suppress the
  numeric table.
- **Verify:** a GUI test that patches `case_integrity_report` to raise and asserts the
  view shows an "unavailable" message and never the verified/modified counts.
- **Priority:** P2 · **Confidence:** high — read the whole path.
- **Fingerprint:** `2eaeeac3`

### [P2] The authorization record for a confirm-gated action can fail silently — `kokertechdfs/ui/module_window.py:577`

- **Axis:** security (audit trail)
- **Verdict:** confirmed
- **Evidence:** after a confirm-gated action finishes, `_on_result` calls
  `append_auth_record(...)` inside `try: ... except Exception: pass  # best-effort;
  never block the UI` (`module_window.py:570`–`:577`), then emits `action_finished`
  as if the record existed.
- **Scenario:** the case directory is read-only, the disk is full, or the log is held
  open by another process. The action runs, the result appears, and no line is written
  to `<case>/logs/auth.jsonl`.
- **Consequence:** the case bundle ships without the authorization record for a
  high-risk action, and nothing told the operator. The log is the evidence that the
  action was authorized; its absence is indistinguishable from the action never
  having happened.
- **Fix:** catch, then report — a status-bar error naming the log path, and keep the
  failure in the result dictionary so the export carries it. "Never block the UI" is
  right; "never say" is not.
- **Verify:** patch `append_auth_record` to raise, run a confirm-gated action, assert
  an error is surfaced and that the result records the failed write.
- **Priority:** P2 · **Confidence:** high — read the whole path.
- **Fingerprint:** `5334bfe5`

### [P3] A missing `tshark` is reported as "Handshake capture timeout" — `dfs/modules/exploitation/wifi/handshake.py:436`

- **Axis:** correctness
- **Verdict:** confirmed
- **Evidence:** `_check_handshake` catches `FileNotFoundError` among the process
  errors and returns `False`, exactly like "no handshake in this file". The caller
  (`dfs/modules/exploitation/wifi/handshake.py:170`) loops `time.sleep(5.0)` until
  the timeout and then sets
  `state = TIMEOUT`, `error = "Handshake capture timeout"`.
- **Scenario:** an examiner box without `tshark`. `capture()` sleeps the full
  `timeout_s` (120 s by default, twice per deauth run) and reports that no handshake
  was captured.
- **Consequence:** the run says the evidence is absent when the ability to check was
  absent. It also wastes two minutes per attempt.
- **Fix:** have `_check_handshake` return a three-state result (`found` / `not_found` /
  `cannot_check`); on `cannot_check` stop the loop at once and set the error to
  "tshark is not available; the capture was not verified".
- **Verify:** patch `subprocess.run` to raise `FileNotFoundError` and assert the
  result error names the missing tool and the call returns without sleeping.
- **Priority:** P3 · **Confidence:** high — both branches read.
- **Fingerprint:** `12b0b28f`

### [P3] Unpacking refuses any member whose name merely contains `..` — `dfs/core/path_safety.py:54`

- **Axis:** correctness
- **Verdict:** confirmed
- **Evidence:** `if ".." in stripped: raise ValueError(...)` is a substring test, not a
  component test. Executed: `validate_archive_member("assets/a..b.js")` raises
  `Unsafe archive member path`; `assets/ok.png` passes.
- **Scenario:** an APK that ships a legitimate asset with two consecutive dots in its
  name. `safe_extract_zip` raises, `unpack_archive` propagates, and the unpack pipeline
  for that APK fails.
- **Consequence:** one oddly named asset blocks the whole unpack of an otherwise
  ordinary app. The traversal control does not need the substring test — the
  `pure.parts` check two lines below and `ensure_child_path` already reject `..` as a
  component.
- **Fix:** drop the substring test; keep the component check and the resolved-path
  containment check.
- **Verify:** a test asserting `validate_archive_member("assets/a..b.js")` returns, and
  that `../x` and `a/../../x` still raise.
- **Priority:** P3 · **Confidence:** high — reproduced.
- **Fingerprint:** `15467875`

### [P3] USB backup tar extraction has no byte budget — `dfs/modules/exploitation/usb/backup.py:272`

- **Axis:** security (resource exhaustion), correctness
- **Verdict:** confirmed
- **Evidence:** the loop over `archive.getmembers()` validates each name and skips
  non-files, then `shutil.copyfileobj(source, handle)` writes the member whole, with no
  per-entry or total cap. The APK path in the same change grew exactly those two caps
  (`dfs/core/path_safety.py:67`).
- **Scenario:** a crafted `.tar` backup presented as evidence, with one member of
  several gigabytes, or many members summing past the free space of the case volume.
- **Consequence:** the extraction fills the disk the case lives on, and the failure
  arrives as an `OSError` from whichever write happens to hit the end, not as "this
  archive exceeded the budget". The tar path is the one a hostile file can reach.
- **Fix:** reuse the bounded copy from `safe_extract_zip` (or export it as a helper)
  and apply the same declared-size check plus a running total.
- **Verify:** a test with a member declared over a small `max_entry_bytes` asserting a
  refusal and no partial file larger than the budget.
- **Priority:** P3 · **Confidence:** high — read the whole path.
- **Fingerprint:** `6df9e121`

### [P3] Raw AB payload extraction skips a fixed 24 bytes, but the header is four variable-length lines — `dfs/modules/exploitation/usb/backup.py:309`

- **Axis:** correctness
- **Verdict:** confirmed
- **Evidence:** `_extract_raw_backup` reads the magic, then `src.read(24)` and copies
  the rest. The header is `ANDROID BACKUP\n<version>\n<compressed>\n<encryption>\n`;
  it is exactly 24 bytes only when the encryption line is `none`.`analyze_backup` in the same file was changed to read four lines because of this (`backup.py:357`).
- **Scenario:** an encrypted `.ab` (`AES-256`) extracted with `decrypt=False` through
  the new `--raw` flag. The payload starts four bytes into the `AES-256` line.
- **Consequence:** the extracted `.bin` is not the payload; it carries the tail of the
  header. Anyone comparing it to a reference payload sees a mismatch that is the
  tool's, not the evidence's.
- **Fix:** parse the four header lines and skip `len(header_bytes)`; assert the fourth
  line is `none` before calling the remainder a payload.
- **Verify:** a fixture `.ab` with an `AES-256` header; assert the extracted bytes
  start exactly after the fourth newline.
- **Priority:** P3 · **Confidence:** high — header format and both code paths read.
- **Fingerprint:** `7f46633a`

### [P3] `dfs --version` costs 1.6 s because the entry point imports the whole command tree — `dfs_headless_cli/main.py:9`

- **Axis:** performance
- **Verdict:** confirmed
- **Evidence:** measured on this workstation: `python -m dfs_headless_cli.main
  --version` takes **1,597 ms** wall. `-X importtime` attributes **597 ms** cumulative
  to `dfs.core.adb`, 578 ms to `dfs.core.execution_policy`, 568 ms to
  `dfs.core._case_store`, 529 ms to `dfs.core.logging` (274 ms of it `structlog`).
  `dfs_headless_cli/main.py` imports every command group at module scope
  (`dfs_headless_cli/main.py:9`–`dfs_headless_cli/main.py:34`).
- **Scenario:** any invocation, including `--version` and `--help`, or a shell
  completion call.
- **Consequence:** every CLI command pays roughly a second before Click parses its
  first argument. On Windows, where process start is already slow, this is the
  difference between a snappy tool and a sluggish one — and it is paid per invocation
  by scripts that shell out in a loop.
- **Fix:** register command groups lazily (a `click.Group` subclass resolving
  subcommands on demand) so `--version` and `--help` never import `dfs.core.adb` or
  the case store.
- **Verify:** `python -X importtime -m dfs_headless_cli.main --version` before/after;
  target under 600 ms and no `dfs.core.adb` line.
- **Priority:** P3 · **Confidence:** high — measured.
- **Fingerprint:** `21b83da1`

### [P3] The auth log re-reads the whole file for every append — `kokertechdfs/auth_log.py:161`

- **Axis:** performance, scale
- **Verdict:** confirmed
- **Evidence:** `append_auth_record` computes `prev_hash` by calling
  `_last_entry_hash(path)`, which opens the log and parses every line to find the last
  `entry_hash` (`auth_log.py:105`). Measured appends into one file: 100 → 11.9 ms each,
  200 → 10.8, 400 → 12.8, 800 → **16.0** (12.8 s for the 800).
- **Scenario:** a long case where several hundred confirm-gated actions accumulate.
  The per-append cost grows with the file, and each append is one GUI action.
- **Consequence:** the log write gets slower as the case gets more valuable. At the
  measured rate a case with a few thousand entries spends tens of seconds in the UI
  thread's write, which is also the path that can time out on a network share.
- **Fix:** keep the last hash in a small sidecar (`auth.jsonl.tail`) or read only the
  final line; either removes the O(n) re-read without changing the chain.
- **Verify:** the same timing script with 1,600 records; per-append time should stay
  flat.
- **Priority:** P3 · **Confidence:** high — measured.
- **Fingerprint:** `cc9b7528`

### [P3] A bundle export silently offers no filters when the manifest cannot be read — `kokertechdfs/ui/export_orchestrator.py:195`

- **Axis:** correctness, UI
- **Verdict:** confirmed
- **Evidence:** `_discover_bundle_filters` returns `[], [], []` on any exception.
  `export_dialog` only draws a filter group when the list is non-empty
  (`kokertechdfs/ui/export_dialog.py:238`) and labels each group "(empty = all)", so
  an empty list means "no filter" in both places.
- **Scenario:** a manifest that fails to load — the same corrupted case that produces
  finding 2. The bundle dialog opens showing only "Include registered artifacts".
- **Consequence:** the operator believes the case has no categories to choose from and
  exports everything. A bundle intended to be scoped to one device or one command
  leaves the machine with all of it.
- **Fix:** return a `(filters, error)` pair; on error show a warning in the dialog and
  disable Export until the operator acknowledges that everything will be included.
- **Verify:** patch `load_case_manifest` to raise, open the dialog, assert the warning
  and the disabled button.
- **Priority:** P3 · **Confidence:** high — both sides read.
- **Fingerprint:** `a80c0045`

### [P3] The 8 MB scan ceiling is declared a third time in the file that was meant to single-source it — `dfs/modules/apk/_code_signals.py:22`

- **Axis:** lean, standards
- **Verdict:** confirmed
- **Evidence:** `_archive_reads.MAX_ENTRY_BYTES = 8 * 1024 * 1024`;
  `secrets.MAX_ENTRY_BYTES` now aliases it; `_code_signals._ENTRY_SCAN_BYTES = 8 * 1024
  * 1024` is a fresh literal of the same number, introduced by this change, and
  `_code_signals.py:132` bounds its read with it.
- **Scenario:** someone raises the shared ceiling to 16 MB to accommodate a large
  asset. `secrets` follows; `_code_signals` silently keeps 8 MB and reports more
  entries as truncated.
- **Consequence:** exactly the defect the 2026-10-23 audit recorded as "the 8 MB
  ceiling declared twice and kept equal by hand", reduced by one and re-created by
  one. Two knobs now claim to be the scan ceiling.
- **Fix:** `from dfs.modules.apk._archive_reads import MAX_ENTRY_BYTES as
  _ENTRY_SCAN_BYTES`.
- **Verify:** a test asserting `_code_signals._ENTRY_SCAN_BYTES is
  _archive_reads.MAX_ENTRY_BYTES`.
- **Priority:** P3 · **Confidence:** high — read both files.
- **Fingerprint:** `b3310ac8`

## Needs validation

| # | Hypothesis | Blocked at | Missing fact | Safe plan | Linked evidence |
|---|---|---|---|---|---|
| 1 | WPA capture never reports success because it verifies `capture_<bssid>.cap` while `airodump-ng -w <prefix>` writes `<prefix>-01.cap` | `dfs/modules/exploitation/wifi/handshake.py:170` | airodump-ng's exact output naming for `-w` | run `airodump-ng --help` on a Linux box and capture one frame into a scratch dir; or add a fixture that asserts the path passed to `_check_handshake` | every test stubs `_check_handshake` (`tests/modules/exploitation/test_wifi_hotspot.py:25`, `tests/unit/test_wifi_handshake_paths.py:39`); nothing in the repo creates `<prefix>.cap` |

## Rejected / considered and dropped

| Item | Why it was dropped |
|---|---|
| Command injection through `subprocess` | No `shell=True` anywhere; every call passes an argv list, and the `nosec B603` annotations carry reasons. |
| SQL identifier injection in `dfs/modules/extraction/_browser_common.py:24` and `dfs/modules/extraction/messaging.py:94` | Both helpers interpolate the table name, but neither has a production caller — grepping `_table_columns(` returns only the two definitions and one test. Dead code; reported as advice, not a finding. |
| `pickle` / `yaml.load` / `os.system` | None in production code. |
| XXE through the XML parsers | Every path uses `defusedxml`. |
| Rust panic on WPS checksum (`dfs-core/src/exploit/wps.rs:14`) | `to_digit` runs on a `format!("{:08}", u32)`, so every character is a digit; unreachable. |
| Poisoned `RwLock` in the YARA cache (`dfs-core/src/yara_scan.rs:29`) | Reaching it needs a panic while a lock is held; every lock body is a map/list operation on plain values. No reachable trigger. |
| A partially extracted APK left in the output directory | `safe_extract_zip` raises, `unpack_archive` propagates, and no surface then reports a completed unpack. Cleanup would be neat, but nothing claims success. |
| `custody.save_log` removed by the change | Grep confirms no caller in source, tests, docs or scripts; the changelog records the removal. |
| CRLF noise (852 hits in the sweep) | A Windows worktree artefact; `.gitattributes` normalises on commit. |
| Version drift | Fixed in this pass; `dfs --version` now prints `KokertechDFS v1.1.0 (engine dfs v1.1.0)`, matching `pyproject.toml` and `dfs/__init__.py`. |

## Coverage

| Area | Files | Treatment |
|---|---|---|
| Changed source (the 46-file worktree diff) | 31 | full read of each hunk, both sides where code moved |
| `dfs/modules/credentials/` | 5 | full (`_keystore_inventory`, `keystore`, `pin`, `_passkey_exports`, `fido2`) |
| `dfs/modules/apk/` | 8 | full (archive reads, code signals, decompile paths, secrets) |
| `dfs/modules/exploitation/{wifi,usb,zeroclick}/` | 6 | full for `handshake`, `wps`, `backup`, `chain`, `cve_2025_48593`; read around claims elsewhere |
| `kokertechdfs/` | 7 | read around claims (`module_window`, `manifest_viewer`, `export_orchestrator`, `export_dialog`, `auth_log`, `workers`, `device_poller`) |
| `dfs-core/src/` | 8 | read around claims (FFI surface, casts, locks) |
| `dfs_headless_cli/` | 5 | read around claims (`main`, `exploit/*`, `wifi`) |
| Rest of the tree | ~1,600 | sweep signals only: secrets by shape, suppressions, debug leftovers, unsafe blocks |

Not read in full: the 29 per-vector exploitation modules outside the changed hunks,
the report renderers, and the TUI. Their absence from this report is not a clean bill.

## Method and limits

- **Sweep:** `audit_sweep.py`, 1,877 files (1,654 text, 223 binary), 95,953,366 bytes.
  Every bulk directory it excluded was confirmed generated.
- **Reading:** diff first (all 46 changed files), then the modules the diff depends on,
  then the six delegated searches, then a second read of each survivor.
- **Verification:** three candidates reproduced by execution (corrupt keystore
  database → `[]`; `assets/a..b.js` → refused; a fresh corpus generation differing
  from the committed one), two measured (CLI cold start, auth-log growth), the rest
  verified by source trace. The full test suite was run: 2 failed, exit 1, both
  failures the corpus drift above. `check_citations.py` run on this file.
- **Limits:** no Android device, no Linux tooling (`airodump-ng`, `aireplay-ng`,
  `tshark`), so the WiFi findings are static. The GUI was judged from source, not from
  screenshots. Timing numbers come from one Windows workstation and will differ on
  other hardware. The 2026-10-23 findings were treated as already implemented and
  spot-checked, not re-audited from scratch.

## The one thing

Pin the two Ethernet fields in `scripts/gen_fuzz_corpus.py` and regenerate the
corpus. It is a two-line change that turns a permanently red gate green and removes a
host MAC address from the tree; everything else on this list can wait behind it.

Verdict: the tree is healthy except for a red release gate caused by a generated
corpus that cannot reproduce, plus three medium defects on the failure-reporting path.
Fix the gate first, then those three.
Not checked: anything that requires a real device, a monitor-mode interface, or a
Linux capture toolchain.
