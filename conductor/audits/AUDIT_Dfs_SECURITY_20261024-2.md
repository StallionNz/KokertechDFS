# Audit: Dfs — security — 2026-10-24

**Scope:** the whole repository at `3a7bad2`, with the two audit-fix commits
(`1245cfd..HEAD`) read hunk by hunk. Excluded: generated output (`.venv*`, `target`,
`build`, `dist`, caches), confirmed machine output by the sweep.
**Source ref:** `3a7bad2` on `main`; worktree clean except eight untracked audit reports
and the `_audit2/` scratch log directory.
**Load assumed:** a single examiner on a workstation; device data, archives and
databases are attacker-controlled input; the case workspace is the asset to protect.
**Method:** threat model → surface map → candidate ledger → execution of two
candidates → static trace for the rest → counterevidence pass → `check_citations.py`.

## Executive summary

| Severity | Count |
|---|---|
| critical | 0 |
| high | 0 |
| medium | 1 |
| low | 1 |

**Recommendation:** keep the handshake capture inside the case before the next release.
There is still no remote attack surface here: both defects are evidence-handling, not
code execution.
**Coverage:** 22 changed source files read in full or over every line a claim depends
on, 60 more read around their claims by delegated search.
**Confidence:** high for the read scope; the POSIX mode of a capture file is
`needs_validation` because this host cannot create one.

## Threat model (repository-scoped)

- **Components:** Python engine (`dfs/`), Rust extension (`dfs-core/`), Click CLI
  (`dfs_headless_cli/`), PySide6 GUI (`kokertechdfs/`), Rust TUI, PowerShell wrapper.
- **Entry points:** device output over ADB (shell text, pulled files), archives
  (APK, `.tar`, `.ab`), SQLite databases, pcap files, XML/JSON artifacts, CLI/GUI
  arguments. The GUI is local; there is no network listener.
- **Attacker capabilities considered:** a hostile file or archive handed to the
  examiner; hostile database contents; a booby-trapped app or backup on the device; a
  second local user on the workstation.
- **Trust boundaries:** device/file input → parsers; parser output → case store; case
  store → report and GUI; action → authorization log; capture tool → case artifact.
- **What matters here:** evidence integrity and attribution. A forensic tool's security
  property is that what it reports is what it read, and that what it collected is still
  there when someone else opens the case.
- **Stated policy:** `AGENTS.md` rule 4 makes failure distinguishable from absence a
  central correctness rule; the `[Unreleased]` changelog records the same intent.

## Findings

### [P1] The handshake capture lands in a shared temp directory instead of the case — `dfs_headless_cli/exploit/wifi.py:243`

- **Axis:** security (evidence integrity, local disclosure)
- **Verdict:** confirmed
- **Locations:** `entrypoint` `dfs_headless_cli/exploit/wifi.py:243` (the only
  production capture call, with no output directory) · `root_control`
  `dfs/modules/exploitation/wifi/handshake.py:159` (`output_dir` defaults to
  `tempfile.gettempdir()`) · `sink` `dfs/modules/exploitation/wifi/handshake.py:182`
  (deterministic `capture_<bssid>` prefix) and `dfs_headless_cli/exploit/wifi.py:272`
  (only the JSON is written into the case).
- **Evidence:** the CLI hands `capture()` no `output_dir`, so the code writes the `.cap`
  to the process temp directory. Reproduced with a stubbed start/check: the recorded
  path was `…\AppData\Local\Temp\capture_aabbccddeeff-01.cap`. The JSON written to
  `<case>/derived/handshake_<bssid>.json` contains that path as `handshake_file`.
- **Scenario:** an examiner captures a handshake in a lab-mode run against a client AP.
  The artifact worth cracking is outside the case directory from the first second.
- **Consequence:** the primary evidence is not hashed into the case, not in the custody
  chain, and not in the bundle a second examiner receives; the OS temp cleaner can
  delete it, and on a multi-user host it is readable under the default umask. The
  record still says the handshake was captured.
- **Fix:** require an output directory and pass the case's `derived/` path; remove the
  temp fallback for evidence.
- **Verify:** `pytest` for a capture called without `output_dir` (must refuse) and a
  CLI test asserting the reported file is under the case.
- **Priority:** P1 · **Confidence:** high — every caller traced, path printed by
  execution; only the POSIX mode bits are unverified (`needs_validation`).
- **Counterevidence considered:** the CLI accepts `--output`, but it names the JSON
  only; no GUI or TUI path calls `capture()` at all. The temp fallback therefore has no
  legitimate production use.
- **Fingerprint:** `c4f0a7b2`

### [P3] The `.ab` payload copy is exempt from the extraction budget — `dfs/modules/exploitation/usb/backup.py:416`

- **Axis:** security (resource exhaustion)
- **Verdict:** confirmed
- **Locations:** `entrypoint` `dfs/modules/exploitation/usb/backup.py:409` ·
  `root_control` missing at `:416` · `sink` `:416` (`shutil.copyfileobj` with no cap).
- **Evidence:** the `.tar` branch was brought under `copy_entry_bounded` in this pass,
  but the `.ab` branch still copies the payload with
  `shutil.copyfileobj(source, destination, _COPY_CHUNK_BYTES)`. Reproduced: with both
  backup caps monkeypatched to 1024, a 2 MiB `.ab` still wrote 2,097,152 bytes.
- **Scenario:** a crafted `.ab` presented as evidence, larger than the free space on
  the case volume.
- **Consequence:** the extraction fills the volume the case lives on and fails as a
  generic `OSError`; the two extractors disagree about the same stated limit.
- **Fix:** stream the payload through `copy_entry_bounded` with `MAX_BACKUP_*`.
- **Verify:** the same harness raises `ValueError` and leaves no oversized file.
- **Priority:** P3 · **Confidence:** high — reproduced.
- **Counterevidence considered:** the source file already occupies its size on disk, so
  the marginal damage is a second copy, not an unbounded expansion. That is why this is
  low rather than medium.
- **Fingerprint:** `0b5c7f31`

## Needs validation

| # | Hypothesis | Blocked at | Missing fact | Safe plan | Linked evidence |
|---|---|---|---|---|---|
| 1 | A capture written to `/tmp` by `airodump-ng` is 0644 under the default umask, so another local user can read the handshake | `dfs/modules/exploitation/wifi/handshake.py:159` | airodump-ng's file mode on the deployment OS | on a disposable Linux box, capture one packet into a scratch dir and `stat -c '%a %U' <prefix>-01.cap`; compare with the mode `<case>/logs/auth.jsonl` now gets (0600) | S1 |

## Rejected / considered and dropped

| Item | Why it was dropped |
|---|---|
| Command injection via `subprocess` | No `shell=True`; every call is an argv list with a `nosec B603` reason. |
| SQL injection through table names | All four interpolation sites now use `quote_identifier`; hostile-name tests added this pass. |
| Path traversal in archive extraction | Names and resolved destinations validated; `raw_backup_data.bin` is a fixed name inside the output directory. |
| Zip/tar expansion bombs | Bounded per entry and per archive; the `.ab` gap is reported above, not suppressed. |
| Token/certificate handling | No TLS verification disabling, no pinned-but-expired certificate in the tree. |
| Deserialization (`pickle`, `yaml.load`, `eval`) | None in production code. |
| XXE | Every XML entry point uses `defusedxml`. |
| Rust FFI and memory safety | No reachable `unsafe`; casts bounded by preceding length checks; corpus replay passes. |
| Authorization-log permissions | Fixed this pass: `os.open(..., 0o600)` and a `0700` parent; POSIX assertions added. |
| Authorization record write failure | Fixed: reported in the banner, the log and the result. |
| Evidence databases rewritten on open | Parsers open `mode=ro`; journal recovery cannot rewrite an export. |
| Secret values reproduced in this report | None; locations only. |

## Coverage

| Area | Files | Treatment |
|---|---|---|
| Diff under review (`1245cfd..HEAD`) | 88 | every security-relevant hunk read |
| Device-data parsers (credentials, apk, extraction, forensics) | 18 | full or read around the claim |
| Exploitation modules (subprocess surface) | 45 | sites enumerated by search; 7 read |
| GUI / auth log | 6 | read around the claim |
| Rust crate (FFI, casts, locks) | 8 | read around the claim |
| Scripts / CI | 4 | read around the claim |
| Report renderers, TUI | — | not read |

Not read: the report renderers and the TUI. Nothing here claims they are clean.

## Method and limits

- **Sweep:** 1,918 files, 96.1 MB; secret-shape hits are test fixtures and scan reports,
  verified by path and line only.
- **Validation:** two candidates reproduced with crafted local inputs (a stubbed capture
  run; a 2 MiB `.ab` against a 1 KiB cap); all others by static trace with the caller
  graph. No sanitizer was needed: both findings are control-flow and resource defects.
- **Execution safety:** all probes ran in a temporary directory, with no network and no
  device access.
- **Limits:** no Android device, no `airodump-ng`/`tshark`, so the capture path is
  static plus stubs; the GUI was judged from source.

## The one thing

Make the capture destination the case, not the system temp directory. Everything else
on this list is a bound or a label.

Verdict: ship after S1; the low can ride with the next change.
Not checked: live capture behaviour and POSIX file modes.
