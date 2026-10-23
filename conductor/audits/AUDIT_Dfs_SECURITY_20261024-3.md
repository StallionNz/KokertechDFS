# Audit: Dfs — security — 2026-10-24

**Scope:** the trust boundaries of an offline forensic tool — what enters from an
examined device or an untrusted file, what the tool writes into a case, what a
report or bundle exposes, and what the audit trail can prove afterwards. Read:
`dfs/core/` (custody, hashing, security, sqlite_io, path_safety, adb,
plugin_loader, http), `dfs/modules/credentials/`,
`dfs/modules/extraction/`, `dfs/modules/forensics/sqlite_analyzer.py`,
`dfs/modules/exploitation/{wifi/handshake,authorization}.py`,
`dfs_headless_cli/`, `kokertechdfs/auth_log.py`. Excluded: `.venv*/`, `build/`,
`dist/`, `dfs-core/src/`, machine-local skill trees.
**Source ref:** `0d1e7d1` on `main`; worktree clean before the run, scratch
`_audit4/` and probe scripts present during it (both removed before this report
was written).
**Load assumed:** one examiner at a workstation, one case open, evidence arriving
either from adb or as files copied in. Threat actors considered: the examined
device (its databases and strings are hostile), a third party who hands over a
case bundle, and anyone with write access to the examiner's own case directory
after acquisition.
**Method:** sweep profile (1,956 files), delegated searches for process
execution, file writes and path handling, targeted reads of the code that decides
"what is evidence" and "did it change", plus three runnable probes.

## Executive summary

| Severity | Count |
|---|---|
| critical | 0 |
| high | 1 |
| medium | 1 |
| low | 0 |

**Recommendation:** fix the high finding before the next release; the medium
undermines the product's own audit claim and belongs in the same sprint.
**Coverage:** 8 files read in full, ~12 read as targeted windows; the Rust crate
and the GUI shell were not read.
**Confidence:** high for both confirmed findings — both were reproduced locally
through shipped entry points, not inferred from a pattern.

## What this project does

KokertechDFS acquires Android evidence offline, stores it in a case workspace,
and produces reports whose credibility rests on two controls: a SHA-256 digest
recorded when evidence enters the case, and an audit trail of who did what. Both
findings below are about a control the product advertises being defeated by the
product itself, without an attacker anywhere in the loop.

## Findings

### [P1] Open evidence databases read-only so a read cannot change the custody hash — `dfs/modules/forensics/sqlite_analyzer.py:55`

- **Fingerprint:** `e0fbe802`
- **Axis:** security (evidence integrity)
- **Verdict:** confirmed
- **Locations:** `entrypoint` `dfs_headless_cli/forensics.py:163`
  (`dfs forensics sqlite <path>` over a case artifact); `root_control`
  `dfs/core/sqlite_io.py:19` (`read_only_uri`, which the analysis path does not
  use); `sink` `dfs/modules/forensics/sqlite_analyzer.py:55`
  (`sqlite3.connect(str(path))`); same pattern at eleven more parsers listed in
  the repo report's `e0fbe802`.
- **Evidence:** the module that documents the rule names this exact failure mode —
  *"An evidence copy opened read-write can be rewritten by SQLite itself (journal
  recovery, a stray `-wal`), after which it no longer hashes to what was logged
  for it"* (`dfs/core/sqlite_io.py:1-8`). `analyze_sqlite` opens read-write
  anyway. SQLite treats the file as live: it rolls a hot journal forward and
  checkpoints a WAL into the main database when the connection closes.
- **Scenario:** a WAL-mode database (Android's default; messaging stores, browser
  history) is acquired into `<case>/evidence/` with its `-wal` and `-shm`
  sidecars and its digest registered. The examiner runs
  `dfs forensics sqlite <case>/evidence/app.db --case-dir <case>`.
- **Consequence:** the evidence bytes change and the custody verdict for that
  artifact becomes `invalid` — the tamper alarm fires on evidence nobody touched.
  Measured:

  ```
  before 5c9dec1886cc01f5f2307ee1ea87f9b32a4cef0f8f9a2c68beebc558013bedab
          evidence/app.db  evidence/app.db-wal  evidence/app.db-shm
  $ dfs forensics sqlite …/evidence/app.db --case-dir …/case3     (exit 0)
  after  3e060bfec903aa1eda0b10aa28b23d9719f21cf54263ffa6d4451b2a418a4e90
          evidence/app.db
  ```

  The control — the same read through `read_only_uri` — left the hash unchanged.
  This is the failure the product's own documentation promises cannot happen:
  `docs/USER_MANUAL.md:342` ("Raw, unmodified extracted artifacts"),
  `conductor/product.md:103` ("tampering makes the custody verdict fail").
- **Counterevidence considered:** the tool owns the case, so could one argue the
  case is the trusted principal and the examiner's own read is self-harm? No: the
  control exists to detect modification *by anyone*, so a tool that modifies
  evidence under its own hash destroys the only signal that can distinguish its
  write from an attacker's. The blast radius is every WAL-mode database, and no
  test would have failed — the suite has none that hashes around a read.
- **Fix:** `sqlite3.connect(read_only_uri(path), uri=True)` in `analyze_sqlite`,
  and at the eleven sibling sites. Keep read-write only where the database is the
  tool's own (`dfs/core/_case_store.py`, `dfs/modules/intelligence/ioc_db.py`).
- **Verify:** `pytest tests/unit/test_forensics_sqlite_analyzer.py` with a test
  that builds a WAL database, copies db/wal/shm into a temp directory, hashes,
  calls `analyze_sqlite`, hashes again, asserts equal. Fails today.
- **Confidence:** high — reproduced through the shipped command, with a
  read-only control that did not change the hash.

### [P1] Persist the audit record of a high-risk action when the case is named once — `dfs_headless_cli/exploit/wifi.py:394`

- **Fingerprint:** `a5b7a46d`
- **Axis:** security (repudiation)
- **Verdict:** confirmed
- **Locations:** `entrypoint` `dfs exploit --case-dir X …`
  (`dfs_headless_cli/exploit/__init__.py:53-91`, which binds the case to the
  scope); `root_control` the per-subcommand `case_dir` parameter, which defaults
  to `None` and is bridged to the scope in exactly one place
  (`dfs_headless_cli/exploit/wifi.py:235`); `sink`
  `AuthorizationManager.record_operation`, which appends to an in-process list
  (`dfs/modules/exploitation/authorization.py:305`); sibling sites: every other
  subcommand in `dfs_headless_cli/exploit/{adb_tcp,bluetooth,hotspot,usb,wifi,zeroclick}.py`.
- **Evidence:** each subcommand ends with `if output or case_dir:` and writes its
  JSON only when one of *its own* flags is set. With the case given at group
  level, both are `None`, the block is skipped, and the only other record channel
  is the in-memory `_records` list, which disappears at process exit. Probed:
  `dfs exploit --lab-mode --dry-run --case-dir C wifi rogue-ap --ssid Corp`
  printed `Rogue AP 'Corp' deployed successfully!`, exited 0, and left `C`
  containing no files.
- **Scenario:** any lab-mode or case-authorized high-risk action — rogue AP, MITM,
  WPS attack, zero-click chain — run the way the CLI's own comment describes as
  the intended usage ("a run that names it once must not have to repeat it").
- **Consequence:** the case ends up with no record that a high-risk action ran,
  no target, no result, and no dry-run marker. An examiner cannot show what was
  done to the device; a reviewer reading the case afterwards would conclude
  nothing happened. The exploit surface is exactly the one the project asks to be
  accountable for (lab mode, authorization scopes, audit trail), so the loss of
  the record is the security consequence, not a formatting problem.
- **Counterevidence considered:** the scope itself is created with
  `case_dir`, so the *authorization* is recorded somewhere — but that record is
  the in-memory list too; nothing writes it to disk unless a caller asks for
  `export_audit_trail`. A safe sibling path (`handshake-capture`) exists and is
  the negative control: the defect is the absence of that line elsewhere, not an
  inherent limit.
- **Fix:** add `case_dir = case_dir or getattr(scope, "case_dir", None)` to each
  writing subcommand, or pass the scope's case through one shared helper; and
  fail loudly when a high-risk action has no destination instead of printing
  success and dropping the record.
- **Verify:** `pytest tests/unit/test_exploit_cli_wrappers.py` with a test that
  invokes `wifi rogue-ap --ssid Corp` against an object whose
  `scope.case_dir` is set and asserts a file appears under `derived/`. Fails
  today.
- **Confidence:** high — reproduced with the shipped CLI; the scope fallback
  appears once in the whole `exploit/` package.

## Needs validation

| # | Hypothesis | Blocked at | Missing fact | Safe plan | Linked evidence |
|---|---|---|---|---|---|
| 1 | An interrupted `adb pull` leaves a truncated file at the evidence path, and callers that only check `exists()`/`st_size > 0` then parse it as complete evidence. | No adb binary, no device. | Whether this adb version leaves a partial file after a timeout or unplug, and whether any caller reads it. | Fake `adb` fixture that writes half the file and exits 1; assert the pull either removes the partial file or records a failure, and that no reader accepts it. | `dfs/core/adb.py:273-294`, `dfs/modules/credentials/wifi.py:71` |

## Rejected / considered and dropped

| Item | Why it was dropped |
|---|---|
| Plugin "sandbox" is cosmetic (`builtins.__import__` wrapper) | A plugin is arbitrary Python from a user-chosen directory; `exec`, `open` and `importlib.import_module` bypass the wrapper, and none of those is blocked. There is no boundary here to defeat — only a claim worth deleting or documenting as best-effort. |
| HTTP cache trusts a plaintext entry (`"encrypted": false`) | The cache is per-user and already writable by whoever could plant the file; the payload is metadata the user requested. Self-impact only. |
| Case bundle export could ship files outside the case | Refuted by measurement: `dfs case register` refuses an outside path by name, so the bundle has nothing external to add. |
| Device-side shell interpolation in `su -c "ls -1 {glob}"` / `pm path {package}` | The command runs on the examined device as shell; the only actor who could inject is the device or the examiner, and neither gains from it. Package names are validated by `_RE_ANDROID_PKG` (`dfs/modules/apk/device_pull.py:17`). |
| Custody seal verification accepts `local_path` from the signature file | Forging it needs the HMAC key; without `DFS_SIGNING_KEY` verification refuses rather than passing. |

## What is already sound

- `dfs case register` refuses an artifact outside the case root and says why —
  the control the bundle track asked for is present and I could not get past it.
- `dfs/core/path_safety.py` bounds extraction per entry and in total, and
  `validate_archive_member` rejects traversal by component rather than substring.
- `kokertechdfs/auth_log.py` writes its records with `0o600` in a `0o700`
  directory and appends rather than rewrites.
- The case integrity verdict treats `modified`/`unreadable` as `invalid`,
  `missing`/`external` as `unverified`, and an empty inventory as `empty` — three
  distinct answers, which is what the project's first rule demands
  (`dfs/core/_case_reporting.py:291-299`).
- Jinja2 renders reports with `select_autoescape` enabled
  (`dfs/modules/reporting/html_report.py:1611`), so device-controlled strings do
  not become markup.

## Coverage

| Area | Files | Treatment |
|---|---|---|
| `dfs/core/` (custody, hashing, security, sqlite_io, path_safety, adb, http, plugin_loader, case reporting) | 9 | full read of 5, targeted windows of 4 |
| `dfs/modules/exploitation/` (handshake, authorization) | 2 of 30 | handshake in full; authorization read around `record_operation` |
| `dfs/modules/{credentials,extraction,forensics}` | ~20 | skimmed for SQLite opens, shell composition, write sites |
| `dfs_headless_cli/` | 6 | targeted windows over the exploit group and the forensics/report writing commands |
| `kokertechdfs/auth_log.py`, `exports.py` | 2 | `auth_log` read around its write path; `exports.py` skimmed |

Not read: `dfs-core/src/` (all Rust FFI and crypto wrappers), the GUI shell, the
TUI, and any network-facing threat-intel client beyond `dfs/core/http.py`'s cache.

## Method and limits

- Sweep: `audit_sweep.py --out _audit4` — 1,956 files, 97,979,951 bytes.
- Reading: three delegated searches (process execution, artifact writers,
  SQLite opens) and one for path/shell composition, then targeted reads.
- Verification: both findings reproduced with the shipped CLI on this machine;
  `pytest -q` exit 0, `ruff check` / `ruff format --check` / `ty check` exit 0.
  No fuzzing, no sanitizer run, no Rust review.
- Limits: no device and no adb, so device-side behaviour is argued from source;
  no independent attacker model beyond the three actors named in *Scope*; the
  timing and suite figures live in the ALLMODES report.

## The one thing

Make the tool read evidence without writing it — until then, the digest the case
records can be invalidated by the examiner's own analysis, and the integrity
verdict cannot tell that apart from tampering.

Verdict: fix `e0fbe802` before the next release; `a5b7a46d` in the same sprint.
Not checked: what a real `adb pull` leaves behind when it fails.
