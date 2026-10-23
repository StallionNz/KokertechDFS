# Audit: Dfs — repo — 2026-10-24

**Scope:** `C:/Projects/Dfs` (project root). Excluded: `.venv`, `.venv-312`, `target`,
`dfs-core/fuzz/target`, `build`, `dist`, every `__pycache__` and cache directory — the
sweep confirmed each is generated output, not authored source. `conductor/archive/` was
read only as history.
**Source ref:** `3a7bad2` on `main`; worktree clean except eight untracked
`AUDIT_Dfs_*_2026*.md` reports and the `_audit2/` scratch log directory.
**Load assumed:** one examiner on one workstation, analysing one case at a time, with
device data and archives treated as untrusted input. Nothing here is a server.
**Method:** sweep (`audit_sweep.py`, 1,918 files / 96.1 MB) → read of the two-commit
diff (`1245cfd..HEAD`, 83 files) and the code each hunk touches → six delegated search
passes (failure-as-empty, security sinks, Rust, GUI/CLI state, tests/release, scale) →
targeted execution of four candidates → full suite twice (with and without the
per-test timeout) → `check_citations.py`.

## Executive summary

| Severity | Count |
|---|---|
| critical | 0 |
| high | 0 |
| medium | 3 |
| low | 3 |

**Recommendation:** fix finding 1 (it is the red gate) and finding 2 (the product's
primary capture artifact leaves the case) before the next release.
**Coverage:** 24 files read in full or over every line a claim depends on, 60 more read
around their claims by delegated search, ~1,650 covered by sweep signals only.
**Confidence:** high for the read scope, medium overall — no Android device, no Linux
capture tooling, so runtime claims about airodump-ng/tshark stay static.

## What this project does

KokertechDFS is an offline Android forensics engine: a Python engine (`dfs/`) with a
Rust extension (`dfs-core/`) for parsing and crypto, a Click CLI, a PySide6 desktop GUI
and a Rust TUI. It pulls evidence from a device, parses databases and archives, records
a chain of custody, and produces reports. Its central promise is that a **failed
acquisition is never reported as absent evidence** — most of the last two passes closed
gaps in that promise, and the defects below are the ones still open.

## Findings

### [P1] The footprint gate walks every generated file before filtering, and its own test now times out — `scripts/check_footprint.py:198`

- **Axis:** perf, tests, release
- **Verdict:** confirmed
- **Evidence:** `source_files()` iterates `sorted(REPO_ROOT.rglob("*"))`, calls
  `path.is_file()` on every result, and only then applies `is_local_only`. Measured
  here: **54.54 s** to yield **935** files. `tests/unit/test_footprint_policy.py:133`
  calls `policy.main([...])` four times, and each call re-runs the whole walk; with
  `pyproject.toml:81` at `timeout = 120`, `pytest` killed the test and the suite exited
  **1** (log: `Timeout` inside
  `test_the_cli_fails_closed_when_it_inspects_nothing`, with the stack in
  `source_files` → `Path.is_file`).
- **Scenario:** run the suite on a workstation that has `.venv`, `.venv-312`, `target`
  and `build` present. The test does 4 × ~54 s of directory walking, crosses 120 s, and
  the run ends on a timeout.
- **Consequence:** the release gate is red for a reason that has nothing to do with the
  product, and the footprint verdict is never computed. The same test passes with
  `--timeout=300` (verified), so the numbers, not the logic, are the failure.
- **Fix:** prune before descending — `os.walk(REPO_ROOT)` and remove
  `is_local_only` directories from `dirs` — and test the path before `is_file()`.
- **Verify:** `time python -c "import ...; list(source_files())"` drops from 54 s to
  under a second; `pytest tests/unit/test_footprint_policy.py` exits 0 under the
  configured 120 s timeout.
- **Priority:** P1 · **Confidence:** high — measured twice as the whole suite (exit 1)
  and as the single test (passes at 300 s).
- **Fingerprint:** `4a17c0d9`

### [P1] A captured handshake is written to the system temp directory, outside the case — `dfs_headless_cli/exploit/wifi.py:243`

- **Axis:** correctness, security (evidence integrity), standards
- **Verdict:** confirmed
- **Evidence:** the CLI calls `capture.capture(bssid=…, interface=…, channel=…,
  dry_run=…)` with no `output_dir`, and `capture()` defaults it to
  `tempfile.gettempdir()` (`dfs/modules/exploitation/wifi/handshake.py:159`). The
  capture prefix is built from the BSSID (`dfs/modules/exploitation/wifi/handshake.py:182`), the found file is
  recorded as `handshake_file`, and the CLI writes only the JSON result into the case
  (`dfs_headless_cli/exploit/wifi.py:272`). Reproduced with a stubbed start/check:
  the recorded file is
  `C:\Users\…\AppData\Local\Temp\capture_aabbccddeeff-01.cap`.
- **Scenario:** `dfs exploit wifi handshake-capture --case-dir <case>` on a real
  network. The `.cap` — the artifact worth cracking — lands in `%TEMP%` (or `/tmp` on
  Linux); the case holds a JSON path to it.
- **Consequence:** the primary evidence is outside the bundle the examiner copies,
  outside the case's hashes and custody entries, and inside a directory the OS may
  clean. On a POSIX box the file is created under the process umask in a shared
  directory with a deterministic name, so a second local user can read it (the mode
  itself is `needs_validation`, below).
- **Fix:** make `output_dir` required (no temp fallback) and pass the case's
  `derived/` directory from the CLI; write the JSON to the same place.
- **Verify:** a test asserting `capture()` refuses to run without an output directory,
  and a CLI test asserting the reported capture file lives under the case directory.
- **Priority:** P1 · **Confidence:** high — traced every caller; the only production
  caller is the CLI above, and the path was printed by execution.
- **Fingerprint:** `c4f0a7b2`

### [P2] A captured handshake records a network name the tool never observed — `dfs/modules/exploitation/wifi/handshake.py:207`

- **Axis:** correctness, standards (evidence integrity)
- **Verdict:** confirmed
- **Evidence:** `capture()` and `deauth_capture()` construct
  `HandshakeInfo(…, essid="Target Network", …)` — a hardcoded literal
  (`dfs/modules/exploitation/wifi/handshake.py:207` and `dfs/modules/exploitation/wifi/handshake.py:316`; the dry-run paths share it at `:167` and
  `:274`). `HandshakeInfo.to_dict()` serializes it, and the CLI writes that dict into
  `<case>/derived/handshake_<bssid>.json`. Reproduced: a simulated successful capture
  returned `essid: 'Target Network'`.
- **Scenario:** capture a handshake from an AP named `CorpWiFi`. The case record states
  the ESSID is `Target Network`.
- **Consequence:** the report asserts a fact about the target that was never read from
  a beacon. An examiner comparing the JSON to the BSSID finds a name that belongs to no
  network, and any downstream correlation by ESSID is wrong.
- **Fix:** take the ESSID from the scan result when the caller has one, and otherwise
  record `None`/`"unknown"` — never a constant that reads as an observation.
- **Verify:** a test asserting a capture with no supplied ESSID serializes `None` (or
  an explicitly unknown marker), and one asserting a supplied ESSID is preserved.
- **Priority:** P2 · **Confidence:** high — literal read, serialization path read,
  reproduced.
- **Fingerprint:** `9d3be614`

### [P3] Raw `.ab` payload extraction ignores the byte budget the tar branch enforces — `dfs/modules/exploitation/usb/backup.py:416`

- **Axis:** security (resource exhaustion), correctness
- **Verdict:** confirmed
- **Evidence:** the `.tar` branch now streams through `copy_entry_bounded` with a
  per-member and per-archive cap, but the `.ab` branch copies the remainder with
  `shutil.copyfileobj(source, destination, _COPY_CHUNK_BYTES)` and no ceiling
  (`dfs/modules/exploitation/usb/backup.py:416`). Reproduced: with `MAX_BACKUP_ENTRY_BYTES` and
  `MAX_BACKUP_TOTAL_BYTES` monkeypatched to 1024, extracting a 2 MiB `.ab` wrote
  **2,097,152 bytes**.
- **Scenario:** a `.ab` backup presented as evidence, larger than the free space on the
  case volume.
- **Consequence:** the volume fills and the failure surfaces as an `OSError` from a
  write, not as "this archive exceeded the budget"; the two extractors disagree about
  the same derived limit.
- **Fix:** copy the payload through `copy_entry_bounded` with the backup ceilings.
- **Verify:** the same harness now raises `ValueError` and leaves no oversized file.
- **Priority:** P3 · **Confidence:** high — reproduced, both branches read.
- **Fingerprint:** `0b5c7f31`

### [P3] A device with no Keystore 2.0 database is reported as a failed keystore read — `dfs/modules/credentials/keystore.py:74`

- **Axis:** correctness
- **Verdict:** confirmed
- **Evidence:** the pull is wrapped in `except Exception as exc:` and every outcome is
  recorded as an acquisition failure (`dfs/modules/credentials/keystore.py:74`–`:79`), then
  `status=acquisitions.status(found=bool(key_entries))` turns any record into
  `"failed"` (`dfs/modules/credentials/keystore.py:96`). Reproduced with a device whose pull raises adb's
  `No such file or directory`: `status == "failed"` even though the file-based
  `/data/misc/keystore` listing was returned.
- **Scenario:** a pre-Android-8 device — the candidate list still includes
  `/data/misc/keystore` — has no `keystore2.sqlite`. `adb pull` fails with "failed to
  stat remote object … No such file or directory", which is knowledge of absence, not
  an unread source.
- **Consequence:** a complete inventory is labelled partial. The examiner either
  discounts a correct listing or spends time chasing an acquisition problem that does
  not exist — the mirror image of the defect the status was added to fix.
- **Fix:** treat adb's missing-file error for the database path as absent (no record),
  and keep permission/timeout/parse errors as failures; or add a distinct `absent`
  state rather than folding it into `failed`.
- **Verify:** a fake device whose pull raises the adb missing-file message yields
  `status == "empty"` (or `"ok"` with entries) and no acquisition error.
- **Priority:** P3 · **Confidence:** high — reproduced with a fake rooted device.
- **Fingerprint:** `e83a5b47`

### [P3] `dfs --help` still imports every command group — `dfs_headless_cli/main.py:60`

- **Axis:** perf
- **Verdict:** confirmed
- **Evidence:** lazy registration fixed `--version` (measured **353 ms**, no
  `dfs.core.adb` import) but `--help` resolves each name through `get_command`, which
  imports the module to obtain short help (`dfs_headless_cli/main.py:60`). Measured: **1,728 / 1,796 /
  1,962 ms** for `--help`, and `-X importtime` records a `dfs.core.adb` import on that
  path.
- **Scenario:** `dfs --help`, `dfs <group> --help` discovery, or a shell-completion
  call.
- **Consequence:** the fix's own acceptance criterion — "`--version` and `--help` never
  import `dfs.core.adb`" — holds for one of the two paths. Help is the first command a
  new user runs, and it still costs the full tree.
- **Fix:** carry each group's short help in the lazy registration table (or a cached
  mapping) so the root help renders without importing the command modules.
- **Verify:** `-X importtime` on `CliRunner().invoke(cli, ["--help"])` reports no
  `dfs.core.adb`, and the measured wall time drops under 600 ms.
- **Priority:** P3 · **Confidence:** high — measured three times, import list read.
- **Fingerprint:** `7c1de9a0`

## Needs validation

| # | Hypothesis | Blocked at | Missing fact | Safe plan | Linked evidence |
|---|---|---|---|---|---|
| 1 | The temp capture file is readable by other local users on POSIX (airodump-ng creates it under the process umask in `/tmp`) | `dfs/modules/exploitation/wifi/handshake.py:159` | the deployment OS and the umask of `airodump-ng` | on a disposable Linux box, run `airodump-ng -w /tmp/probe` for one packet in a scratch dir and read `stat -c '%a %U' /tmp/probe-01.cap` | finding 2 |

## Rejected / considered and dropped

| Item | Why it was dropped |
|---|---|
| Command injection through `subprocess` | No `shell=True`; every call passes an argv list, and the `nosec B603` annotations carry reasons. |
| SQL identifier injection in `_passkey_exports`, `sqlite_analyzer`, `_browser_common`, `messaging` | All four now quote through `dfs/core/sqlite_io.quote_identifier`; hostile-table tests cover the two extraction helpers. |
| Archive path traversal (zip, tar, `.ab`) | `validate_archive_member` rejects absolute paths, drive letters and `..` components; `ensure_child_path` re-checks containment; exercised with `../../escaped.txt` and refused. |
| Zip bomb / tar bomb | Both extractors bound declared size and the running total; reproduced at a 1024-byte cap. |
| Rust memory safety | No `unsafe` block reachable from parser input; the casts in `pcap.rs`/`network.rs` are bounded by preceding length checks; `cargo test --test fuzz_corpus` replays all 28 seeds. |
| `unsafe`/`unwrap` hits in `dfs-core` | Every `unwrap`/`expect` outside `#[cfg(test)]` is on a static regex, a `format!` of digits, or a `RwLock` whose body is a map/vec operation; none is reachable from untrusted bytes. |
| The authorization log's permissions | Fixed in this pass (`os.open(..., 0o600)`, parent `0700`); asserted on POSIX only. |
| Bundle export widening on a manifest failure | Fixed: the dialog warns and gates Export behind an acknowledgement; tested. |
| Fuzz corpus host dependence | Fixed: pinned link-layer addresses, regenerated, `--check` exits 0. |
| `..` substring refusal | Fixed: `..` is rejected as a component; `assets/a..b.js` now unpacks. |
| `custody.save_log` removed | No caller in source, tests, docs or scripts. |
| CRLF noise (852 hits) | A Windows worktree artefact; `.gitattributes` normalises on commit. |
| `analyze_backup` duplicating the AB header parser | It tolerates truncated headers where `read_ab_header` raises; sharing would change its output, so the duplicate is a decision, not a defect. |

## Coverage

| Area | Files | Treatment |
|---|---|---|
| The two-commit diff (`1245cfd..HEAD`) | 83 | every hunk read, both sides where code moved |
| Credentials (`keystore`, `_keystore_inventory`, `_credential_workflows`) | 4 | full for the changed paths |
| Exploitation `wifi` / `usb` | 3 | full for `handshake`, `backup`, `__init__` |
| Extraction helpers | 2 | full |
| GUI (`module_window`, `manifest_viewer`, `export_dialog`, `export_orchestrator`, `auth_log`) | 5 | read around every claim |
| CLI (`main`, `actions/registry`, `exploit/wifi`) | 3 | read around every claim |
| Scripts / release (`check_footprint`, `gen_fuzz_corpus`) | 2 | full for the changed paths, plus `pyproject.toml`, both workflows |
| Tests (new/changed) | 14 | read in full or at every claim |
| Rust crate | 8 | read around the claims; corpus test executed |
| Rest of the tree | ~1,650 | sweep signals only |

Not read in full: 23 of the 29 exploitation modules, the report renderers, and the TUI.
Their absence from this report is not a clean bill.

## Method and limits

- **Sweep:** 1,918 files (1,688 text, 230 binary), 96,098,202 bytes; every excluded bulk
  directory confirmed generated.
- **Reading:** the full two-commit diff first, then the modules each hunk reaches, then
  the six delegated searches, then a deliberate second read of each survivor with the
  finding in hand.
- **Verification:** four candidates reproduced by execution (footprint walk, capture
  path/ESSID, AB byte cap, legacy-device keystore status), two measured (`--help`
  latency and its import list, appends flat at 11.3–12.0 ms from 100 to 800 records);
  the rest by source trace. `check_citations.py` run on this file.
- **Gates:** `ruff check` 0, `ruff format --check` 0 (678 files), `ty check` 0,
  `gen_fuzz_corpus.py --check` 0, `dfs --version` → `KokertechDFS v1.1.0 (engine dfs
  v1.1.0)`, `pytest` **exit 1** on the timeout in finding 1; the same suite exits 0
  with `-p no:timeout` (the footprint test then passes after ~200 s).
- **Limits:** no Android device and no Linux capture tooling, so the WiFi capture paths
  are static plus stubs. Timing comes from one Windows workstation. The GUI findings
  are from source, not screenshots.

## Worth considering

- Three audit passes left their reports untracked (`AUDIT_Dfs_*`, eight files) while the
  repository tracks the older `SCAN_REPORT_*` files. Commit or delete them, so a later
  run does not have to guess which ones are current.
- `_capture_artifacts` builds a glob from the output prefix; a directory containing
  `[` or `*` would be read as a pattern and never match. `itertools`-free fix:
  compare `path.name` in a plain directory listing instead.

## The one thing

Pass the case's own output directory into `capture()` and make the system temp fallback
go away: the primary handshake artifact is currently written where the OS, not the
examiner, decides how long it lives.

Verdict: block — the suite is red on the footprint timeout, and a captured handshake
leaves the case; fix both, then the ESSID and the remaining lows.
Not checked: live airodump-ng/tshark behaviour and POSIX file modes.
