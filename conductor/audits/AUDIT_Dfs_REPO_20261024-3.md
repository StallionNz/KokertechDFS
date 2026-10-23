# Audit: Dfs — repo — 2026-10-24

**Scope:** the whole tracked tree at `0d1e7d1` — Python engine (`dfs/`), headless
CLI (`dfs_headless_cli/`), PySide6 GUI (`kokertechdfs/`), Rust crate
(`dfs-core/`), scripts, tests and CI. Excluded: `.venv*/`, `build/`, `dist/`,
`target/`, `__pycache__/`, `_audit*/` (machine output and this run's own
scratch), and the local-only `.agents/` skill tree except for the audit scripts
this pass ran.
**Source ref:** `0d1e7d1` on `main`; worktree clean before the run, two
throwaway probe scripts and `_audit4/` scratch present during it (both removed
before the report was written).
**Load assumed:** one examiner at a workstation, offline device forensics, one
case open at a time, cases of a few hundred artifacts. No live device, no adb
binary and no `tshark` on this machine.
**Method:** `audit_sweep.py` profile of 1,956 files / 97,979,951 bytes; five
delegated search batches (process execution and sleeping, artifact writers,
regex over untrusted input, CLI option surface, CI gates); targeted full reads
of the modules named below; three runnable probes for the findings that could be
reproduced; full test suite and repository gates.

## Executive summary

| Severity | Count |
|---|---|
| critical | 0 |
| high | 1 |
| medium | 2 |
| low | 2 |
| info | 0 |

**Recommendation:** fix the high one before the next release; the two mediums in
the same sprint.
**Coverage:** 11 files read in full, ~20 more read as targeted windows, and the
remainder of the 485 tier-1 files neither read nor judged. Four of the five
findings were reproduced through their public entry point; `f6b80839` is read
from source.
**Confidence:** high for the five findings; medium for the overall coverage —
see *Coverage* for what the ledger does not include.

## What this project does

KokertechDFS is an offline Android forensics engine: it acquires evidence from a
device over adb (or from files already on disk), records it in a case workspace
with a SQLite-backed manifest and a hash-chained audit trail, and produces
reports a court can follow. It is built for one examiner on one workstation per
case, and its central promise is that a failed acquisition is never presented as
an absent one, and that a byte it recorded has not changed since.

## Findings

### [P1] Stop the evidence analysers rewriting the databases they read — `dfs/modules/forensics/sqlite_analyzer.py:55`

- **Fingerprint:** `e0fbe802`
- **Axis:** correctness
- **Verdict:** confirmed
- **Evidence:** `analyze_sqlite` opens the path it is given with
  `sqlite3.connect(str(path))` — read-write. The same file ships
  `dfs/core/sqlite_io.py`, whose module docstring states the rule and why: *"An
  evidence copy opened read-write can be rewritten by SQLite itself (journal
  recovery, a stray `-wal`), after which it no longer hashes to what was logged
  for it. A database that will not open read-only is an acquisition failure, not
  a reason to open it for writing."* `read_only_uri` (`dfs/core/sqlite_io.py:19`)
  exists for exactly this and is used by four parsers
  (`dfs/modules/credentials/pin.py:54`,
  `dfs/modules/credentials/_keystore_inventory.py:70`,
  `dfs/modules/credentials/_passkey_exports.py:109`) — the analysis path is not one
  of them.
  The CLI hands it a case artifact directly: `dfs forensics sqlite <path>` calls
  `analyze_sqlite(path)` at `dfs_headless_cli/forensics.py:163`.
- **Scenario:** pull an app database that uses WAL (the default for Android's
  SQLite since 3.7; WhatsApp, Chrome history and most messaging stores are). The
  acquisition copies `app.db`, `app.db-wal` and `app.db-shm` into
  `evidence/` and registers the SHA-256 of `app.db`. An examiner then runs
  `dfs forensics sqlite evidence/app.db --case-dir <case>`. SQLite recovers the
  WAL into the main file and deletes the sidecars on close.
- **Consequence:** the evidence file's bytes change, so the hash recorded at
  acquisition no longer matches and the case's custody verdict turns `invalid` on
  evidence nobody tampered with. The manual sells the opposite
  (`docs/USER_MANUAL.md:342`: "Raw, unmodified extracted artifacts";
  `README.md:68`: "Strict chain-of-custody enforcement"; `conductor/product.md:103`:
  "tampering makes the custody verdict fail"). Measured on this workstation:

  ```
  before 5c9dec1886cc01f5f2307ee1ea87f9b32a4cef0f8f9a2c68beebc558013bedab
          evidence/app.db, app.db-wal, app.db-shm
  $ dfs forensics sqlite _audit4/case3/evidence/app.db --case-dir _audit4/case3
  _audit4\case3\derived\sqlite_app.json          (exit 0)
  after  3e060bfec903aa1eda0b10aa28b23d9719f21cf54263ffa6d4451b2a418a4e90
          evidence/app.db
  ```

  The control through `read_only_uri` left the hash unchanged.
- **Fix:** open with `sqlite3.connect(read_only_uri(path), uri=True)` here, and
  convert the eleven other read-write opens of a device or case database:
  `dfs/modules/extraction/messaging.py:106,136,187`,
  `dfs/modules/extraction/contacts.py:26`, `dfs/modules/extraction/sms.py:27`,
  `dfs/modules/extraction/call_logs.py:28`,
  `dfs/modules/extraction/_browser_parse_chrome.py:19,47,84,125`,
  `dfs/modules/extraction/_browser_parse_firefox.py:15,53`,
  `dfs/modules/forensics/aleapp_compat.py:74`. `dfs/modules/intelligence/ioc_db.py` and
  `dfs/core/_case_store.py` are tool-owned databases and stay read-write.
- **Verify:** `pytest tests/unit/test_forensics_sqlite_analyzer.py` with a new
  case: build a WAL-mode database, copy `db`/`-wal`/`-shm` into a temp dir,
  `sha256_file` before and after `analyze_sqlite`, assert equal — it fails today
  (`5c9d…` → `3e06…`).
- **Confidence:** high — reproduced through the shipped CLI, with a read-only
  control.

### [P1] Record the ESSID the deauthentication capture was given — `dfs/modules/exploitation/wifi/handshake.py:335`

- **Fingerprint:** `d6369bff`
- **Axis:** correctness
- **Verdict:** confirmed
- **Evidence:** `deauth_capture(..., essid: str | None = None)` (line 259) reads
  the caller's name in its dry-run branch (line 290) and then constructs the
  real result with `HandshakeInfo(bssid=bssid, essid="Target Network", ...)` at
  line 335. The CLI passes the observed name on both paths
  (`dfs_headless_cli/exploit/wifi.py:269`), so `--deauth --essid CorpWiFi`
  records `"Target Network"`.
  `CHANGELOG.md:1032` says this was fixed: *"`HandshakeInfo(...,
  essid="Target Network")` filled the field with a constant at all four
  construction sites"* — three were changed, and the fourth is this line.
- **Scenario:** `dfs exploit --lab-mode --case-dir C wifi handshake-capture
  --bssid AA:BB:… --essid CorpWiFi --deauth` on a network that yields a
  handshake.
- **Consequence:** the JSON record under `<case>/derived/` claims the capture is
  from a network called "Target Network". Every later correlation by ESSID — the
  case graph, the report, an examiner comparing two captures — attributes the
  handshake to a name no network has. This is the same evidence-misattribution
  defect the last pass closed on the other three sites.
- **Reproduced:**
  `HandshakeCapture().deauth_capture(..., essid="CorpWiFi")` with the capture
  check patched to FOUND returns `handshake.essid == "Target Network"`.
- **Fix:** `essid=essid` on line 335.
- **Verify:** `tests/unit/test_wifi_handshake_paths.py` — call
  `deauth_capture(..., essid="CorpWiFi")`, assert
  `result.handshake.essid == "CorpWiFi"`. The existing
  `test_handshake_capture_passes_a_known_essid_through`
  (`tests/unit/test_exploit_cli_wrappers.py:747`) only fakes `capture`, which is
  why the gap survived.
- **Confidence:** high — read both construction sites and reproduced the result.

### [P1] Keep the audit record when the case is named once at the group — `dfs_headless_cli/exploit/wifi.py:394`

- **Fingerprint:** `a5b7a46d`
- **Axis:** correctness
- **Verdict:** confirmed
- **Evidence:** `dfs exploit --case-dir X` binds the case to the authorization
  scope, and each subcommand has its own `--case-dir` defaulting to `None`. Only
  `handshake-capture` bridges the two (`dfs_headless_cli/exploit/wifi.py:235`,
  with the comment: *"a run that names it once must not have to repeat it on the
  subcommand"*). Its siblings in `exploit/adb_tcp.py`, `bluetooth.py`,
  `hotspot.py`, `usb.py`, `wifi.py` and `zeroclick.py` all test
  `if output or case_dir:` and quietly write nothing. Nothing else persists the
  operation: `AuthorizationManager.record_operation` appends to
  `self._records`, an in-process list (`dfs/modules/exploitation/authorization.py:305`).
- **Scenario:** `dfs exploit --lab-mode --case-dir C wifi rogue-ap --ssid Corp
  --dry-run`. The rogue AP runs, prints success, exits 0 — and `<case>/derived/`
  stays empty. Reproduced: the run left no file anywhere in `C`.
- **Consequence:** a high-risk action (lab-mode rogue AP, MITM, WPS attack,
  zero-click chain) can execute with no durable record in the case: no result
  JSON, and the in-memory audit trail dies with the process. The one surface a
  reviewer reads afterwards says nothing happened.
- **Fix:** the same line `handshake-capture` already has —
  `case_dir = case_dir or getattr(scope, "case_dir", None)` — at the top of each
  subcommand that writes a record, or once in a shared helper.
- **Verify:** `tests/unit/test_exploit_cli_wrappers.py`: invoke
  `wifi rogue-ap --ssid Corp` with `obj = _make_obj()` and
  `obj["scope"].case_dir = tmp_path`, assert a file exists under
  `tmp_path/derived`; it fails today (the directory is empty).
- **Confidence:** high — reproduced with the shipped CLI; `getattr(scope,
  "case_dir")` appears once in the whole `exploit/` package.

### [P2] Build the record filename from a valid component, not from the SSID — `dfs_headless_cli/exploit/wifi.py:398`

- **Fingerprint:** `1511e36f`
- **Axis:** correctness
- **Verdict:** confirmed
- **Evidence:** `filename=f"rogue_ap_{ssid.replace(' ', '_')}.json"` is handed to
  `case_output_path`, which validates it as a single path component
  (`dfs/core/path_safety.py:33`). Everywhere else the CLI uses `_safe_name`
  (`dfs_headless_cli/_tui_callback_helpers.py:318`). An SSID is attacker-chosen
  and routinely contains `/` ("Home/Office"), `:` or a Windows-reserved name.
- **Scenario and result:** measured on this machine:

  ```
  $ dfs exploit --lab-mode --dry-run wifi rogue-ap --ssid "Corp/WiFi" --case-dir C
  ValueError: case output filename must not contain path separators      (exit 1)

  $ dfs exploit --lab-mode --dry-run wifi rogue-ap --ssid "Corp:WiFi" --case-dir C
  OSError: [WinError 87] The parameter is incorrect: '…\tmpbmbdddq7'
           -> '…\derived\rogue_ap_Corp:WiFi.json'                        (exit 1)
  ```

  Both are tracebacks after `Rogue AP deployed successfully!` was printed; the
  record is never written.
- **Consequence:** on a network whose name contains a separator — common enough
  that a lab SSID list hits it — the operator sees a crash at the end of a
  successful deployment and loses the result record, then has to work out that
  the AP is up and the evidence is missing.
- **Fix:** `_safe_name(ssid)` (or a shared `safe_filename_component`) in the
  filename, as the TUI callbacks do.
- **Verify:** `tests/unit/test_exploit_cli_wrappers.py`: invoke `rogue-ap
  --ssid "Corp/WiFi" --case-dir tmp`, assert exit 0 and a file in
  `tmp/derived/` whose name contains no separator.
- **Confidence:** high — both failures reproduced.

### [P3] Use `timeout_s` in `deauth_capture`, or remove it — `dfs/modules/exploitation/wifi/handshake.py:259`

- **Fingerprint:** `f6b80839`
- **Axis:** correctness
- **Verdict:** confirmed
- **Evidence:** `deauth_capture(..., timeout_s: float = 60.0)` accepts a capture
  window and never reads it: the body sleeps 5 s, sends the deauth, sleeps 10 s,
  checks the capture once, and returns
  (`dfs/modules/exploitation/wifi/handshake.py:317-343`). `capture()`
  does honour `timeout_s` in a loop, so the two entry points of the same class
  disagree about what the parameter means.
- **Scenario:** a caller that asks for a longer window — the documented reason to
  pass 120 s instead of the default — gets 15 s and `Handshake not captured
  after deauth`.
- **Consequence:** a false negative on a quiet network that would have yielded a
  handshake 30 s later, with an error that names the wrong cause. The CLI does
  not expose the parameter at all (`dfs_headless_cli/exploit/wifi.py:262-271`),
  so only library callers and the tests hit it — hence P3, not P2.
- **Fix:** loop the same way `capture()` does, checking the capture prefix until
  `timeout_s` elapses; then pass the CLI option through.
- **Verify:** a test that patches `_check_capture_prefix` to return NOT_FOUND and
  `time` so that `deauth_capture(timeout_s=60)` performs more than one check —
  it performs one today.
- **Confidence:** high — read the whole method; no reference to `timeout_s`
  outside the signature and docstring.

## Needs validation

| # | Hypothesis | Blocked at | Missing fact | Safe plan |
|---|---|---|---|---|
| 1 (`7edbcc3c`) | `_check_handshake` decides FOUND from `"handshake" in result.stdout.lower()` (`dfs/modules/exploitation/wifi/handshake.py:520`), but tshark's default summary for EAPOL frames reads `EAPOL Key (Message 1 of 4)` — so a real capture is reported as `NOT_FOUND` and the run fails with "Handshake not captured". The only test (`tests/unit/test_wifi_handshake_paths.py:144`) fabricates `stdout="handshake detected"`. | No `tshark` on this machine and no fixture capture in the tree; Wireshark Q&A quotes the summary format, not this tree. | The exact stdout `tshark -r <capture>.cap -Y eapol` produces for this project's supported version. | Install tshark in a sandbox, capture one handshake offline, run the command against the file, and record the output as a fixture; then decide from `-T fields -e frame.number` (non-empty output = found) instead of prose. |
| 2 | An interrupted `adb pull` leaves a truncated file at the destination: `AdbClient.pull` writes straight to `local_path` (`dfs/core/adb.py:273-294`) and no caller checks the result for completeness — several only test `exists()` and `st_size > 0` (e.g. `dfs/modules/credentials/wifi.py:71`). | No adb binary and no device here. | Whether a failed or timed-out `adb pull` leaves a partial file on this adb version, and whether any entry point then parses it. | A fake `adb` fixture that writes half the file and exits 1; assert the caller records a failure and that no file remains at the artifact path (pull to a temp name, rename on success). |

## Rejected / considered and dropped

| Item | Why it was dropped |
|---|---|
| Plugin "sandbox" is cosmetic (`builtins.__import__` wrapper, `dfs/core/plugin_loader.py:112`) | A plugin is arbitrary Python loaded from a user-chosen directory; it can `exec`, `open` and reach `importlib` without touching `__import__`. The blocked-module list defeats no boundary the plugin does not already cross, so there is no attack with a consequence to name. Worth deleting or documenting as best-effort, not a finding. |
| HTTP cache accepts `"encrypted": false` (`dfs/core/http.py:139`) | The cache directory is per-user and already writable by whoever could plant the file; the payload is threat-intel metadata the user asked for. Self-impact only. |
| Derived artifacts written non-atomically (`dfs/modules/extraction/location.py:283`, `dfs/modules/exploitation/results.py:334`, `dfs/modules/reporting/chain_of_custody.py:134`) | A crash can leave a truncated JSON, but these are regenerated from the case and are not custody-covered; `dfs/core/serialize.py` already provides the atomic writer where it matters (case manifest, artifact registration). |
| Bundle export could carry a file from outside the case | Refuted by measurement: `dfs case register` refuses an outside path by name (*"Artifact path … is outside the case root …: a case bundle must carry the bytes its manifest claims"*) and `case export --include-registered-artifacts` then has nothing external to add. |
| `deauth_capture` waits 5 s before the first check | Intended (airodump-ng writes its file on the first packet); no wrong result. |
| Global `builtins.__import__` mutation during plugin load races other threads | No demonstrated consequence; plugin loading happens before worker threads start on every surface found, and the wrapper restores in `finally`. |

## Coverage

| Area | Files | Treatment |
|---|---|---|
| `dfs/core/` integrity and case plumbing (`custody.py`, `serialize.py`, `hashing.py`, `security.py`, `sqlite_io.py`, `path_safety.py`, `_case_common.py`, `_case_reporting.py`, `adb.py`, `plugin_loader.py`, `http.py`) | 11 | full read of 7; targeted windows of the other 4 |
| `dfs/modules/exploitation/wifi/` | 1 of 9 | `handshake.py` in full; the other eight skimmed for process/path use |
| `dfs_headless_cli/` exploit + `report.py` + `forensics.py` | 4 | targeted windows; option surface surveyed by grep across all 20 modules |
| `dfs/modules/credentials/` | 4 | `keystore.py`, `wifi.py`, `pin.py`; `_keystore_inventory.py` skimmed |
| `dfs/modules/extraction/`, `apk/`, `network/`, `forensics/` | ~60 | skimmed: SQLite opens, subprocess calls, regexes, write sites |
| `kokertechdfs/ui/` | 1 | `export_orchestrator.py` full; the rest not read |
| tests | 3 | `test_wifi_handshake_paths.py`, `test_exploit_cli_wrappers.py`, `test_footprint_policy.py` |
| CI and gates | 1 | `.github/workflows/ci.yml` full; footprint and citation scripts run |

Not read: `dfs-core/src/` (Rust), most of `kokertechdfs/ui/`, `docs/` beyond the
quoted lines, and the majority of the 1,227 tier-2 files. A finding in any of
those areas would not have been seen by this pass.

## Method and limits

- Sweep: `audit_sweep.py --out _audit4` — 1,956 files, 485 tier-1, 97,979,951 bytes.
- Reading: five delegated searches (process execution and `time.sleep`,
  artifact writers and atomicity, regex over untrusted input, CLI option
  surface, CI gates), then targeted reads of the paths those searches pointed
  at, then three probes.
- Verification: full suite `pytest -q` exit 0 (1,977 tests collected, one skip in
  the progress output; the `integration` marker is deselected by the test
  configuration); the three
  findings marked reproduced were run through their public entry point, not a
  patched private helper; `ruff check`, `ruff format --check` (683 files),
  `ty check`, `scripts/check_doc_paths.py` and `scripts/check_footprint.py
  --check` (936 files, 9.7 MiB) all exit 0.
- Limits: no device, no adb, no tshark, no GUI session; the Rust crate was not
  read. Timing was measured on an idle workstation and is stated in the ALLMODES
  report, not here.

## The one thing

Open every evidence database read-only — one helper already exists, and until
the analysis path uses it, the tool can invalidate the custody record of evidence
the examiner merely looked at.

Verdict: fix `e0fbe802` before the next release; `d6369bff` and `a5b7a46d` in the
same sprint, because both are records that say something untrue.
Not checked: whether a real tshark would ever set `HandshakeCheck.FOUND`, and
whether a failed `adb pull` leaves a parseable partial file.
