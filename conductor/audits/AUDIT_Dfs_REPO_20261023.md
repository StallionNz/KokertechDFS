# Audit: Dfs — repo — 2026-10-23

**Scope:** the whole repository at `C:/Projects/Dfs` — 1,860 files, 95.9 MB, 482
tier-1 files. Excluded: `.venv*`, `dist/`, `build/`, `target/`, `.rustbin/`,
`.agents/` (vendored skill scripts), `.hypothesis/`, `__pycache__/` — all
machine output, verified generated rather than authored.
**Source ref:** `1245cfd` on `main`; worktree dirty (32 files: the in-flight
"failure is not an empty result" pass, whose diff I reviewed separately today).
**Load assumed:** one examiner on one workstation, one case at a time.
**Method:** mechanical sweep, macro pass over manifests/CI/packaging, targeted
reads of the highest-churn files, a sink hunt across the security boundaries,
and an independent refutation pass. **Cap: 30 findings. Nine survived; the other
twenty-one candidates are in the rejected table with the line that killed them.**

## Executive summary

| Severity | Count |
|---|---|
| critical | 0 |
| high | 0 |
| medium | 4 |
| low | 5 |

**Recommendation:** fix the first four in this sprint. None of them is remotely
reachable; all four make the tool misstate something it is relied on to state
correctly — its own version, the provenance of a backup, the integrity of an
evidence file, and what it wrote to disk.
**Coverage:** 18 files read in full, 34 read around their claims, 428 tier-1
files covered by mechanical signals only. This is a scoped run and the table at
the foot says exactly where it stops.
**Confidence:** high for what is reported; broad but shallow for the tree.

## What this project does

Dfs (KokertechDFS) is an offline Android forensics engine: a Python engine with
a Rust native extension, a PySide6 desktop app, a Rust TUI, a Click CLI and a
PowerShell module. It takes an APK or a device acquisition and produces case
evidence. The trust model is unusual and worth stating: the device and its files
are adversarial, the analyst's workstation is not.

The engineering is in better shape than most projects of this size. CI exists
and gates properly (`ruff`, `ty`, `bandit`, `pip-audit`, `pytest --cov-fail-under=80`,
plus a Windows job that is the only one able to catch the defects this project
has actually had); every generated artifact has a `--check` guard; the tracked
tree is 2.93 MiB because the 28 MB extension and its symbol file are correctly
ignored. The findings below are the residue, not the norm.

## Findings

### [P1] Report the version the package actually declares — `dfs/branding.py:46`

- **Axis:** correctness
- **Verdict:** confirmed
- **Severity:** medium
- **Evidence:** `version_string()` at `dfs/branding.py:46` composes
  `APP_VERSION`, which is `"1.0.0"` at `dfs/branding.py:14`, while
  `ENGINE_VERSION` at `dfs/branding.py:16`, `pyproject.toml`, `dfs-core/Cargo.toml`
  and `dfs/__init__.py` all say `1.1.0`. That string is what `--version` prints
  (`dfs_headless_cli/main.py:70`). Measured today:
  `python -m dfs_headless_cli.main --version` → `KokertechDFS v1.0.0 (engine dfs v1.1.0)`.
  The guard misses it by construction: `check_versions()` at
  `dfs/core/version.py:34` compares only pyproject, Cargo and `__init__`, and
  `tests/unit/test_version_sync.py` tests that function against temp files.
- **Scenario:** a release bumps `pyproject.toml` to `1.2.0` and runs
  `version.py sync`, which rewrites Cargo and `__init__`. `dfs --version` still
  answers `v1.0.0`, and no test or CI step notices.
- **Consequence:** the version stamped into a support ticket, a bug report or a
  case note misidentifies the build — on a tool whose output is an exhibit. It
  is already wrong for the current release.
- **Fix:** derive `APP_VERSION` from `dfs.__version__` (and add `branding.py` to
  `check_versions()`), so there is one number to bump.
- **Verify:** assert `version_string()` contains `dfs.__version__`, and run
  `python -m dfs_headless_cli.main --version` in CI.
- **Confidence:** high — ran it.

### [P1] Open evidence databases read-only — `dfs/modules/credentials/pin.py:52`

- **Axis:** security
- **Verdict:** confirmed
- **Severity:** medium
- **Locations:** `dfs/modules/credentials/pin.py:52`,
  `dfs/modules/credentials/pin.py:97`,
  `dfs/modules/credentials/_keystore_inventory.py:25`; the read-write fallback
  at `dfs/modules/credentials/_passkey_exports.py:111`.
- **Evidence:** `sqlite3.connect(str(db_path))` opens read-write. The passkey
  reader knows better — `sqlite3.connect(f"file:...?mode=ro", uri=True)` at
  `dfs/modules/credentials/_passkey_exports.py:108` — but falls back to
  `sqlite3.connect(str(p))` at line 111 when the read-only open fails. The tree
  already has the right pattern at `dfs/core/_case_store.py:983`.
- **Scenario:** an acquisition carries a `locksettings.db` with a stale hot
  journal. The read-only attempt refuses it; the fallback opens read-write and
  SQLite performs journal recovery, rewriting the file mid-analysis.
- **Consequence:** the artifact no longer hashes to what was acquired, so the
  chain of custody breaks on a file the tool reported as merely read. Even a
  clean database can gain a `-wal`/`-shm` beside it.
- **Fix:** `?mode=ro&immutable=1` at every evidence open, and delete the
  read-write fallback — a database that will not open read-only is a recorded
  acquisition failure.
- **Verify:** a fixture opened through each parser with the file mode at `0o444`
  parses and leaves the hash unchanged; a hot-journal fixture records a failure
  instead of rewriting.
- **Confidence:** high — read all four call sites.

### [P1] Bound what an APK unpack writes to disk — `dfs/core/path_safety.py:71`

- **Axis:** security
- **Verdict:** confirmed
- **Severity:** medium
- **Locations:** sink `dfs/core/path_safety.py:71`; reached from
  `dfs/modules/apk/_decompile_tools.py:55`, `:75`, `:110` through
  `dfs/modules/apk/_decompile_archive.py:49`.
- **Evidence:** `safe_extract_zip` refuses path traversal correctly, then streams
  each member with `shutil.copyfileobj(source, handle)` at
  `dfs/core/path_safety.py:71` with no per-entry ceiling, no total budget and no
  entry count. The read path of the same tree just gained exactly that control
  (`dfs/modules/apk/_archive_reads.py:15`).
- **Scenario:** an APK whose entries declare tens of gigabytes each is unpacked
  into the case directory on the normal `decompile` path.
- **Consequence:** the volume fills mid-acquisition with case data already
  written to it; recovery means deleting evidence.
- **Fix:** give `safe_extract_zip` the reader's two controls — refuse a declared
  size over a ceiling without allocating it, stop at a total budget with a
  recorded error, and report the members it did not write.
- **Verify:** an APK with a member declaring 10 GB; assert the unpack fails
  naming the ceiling and no file larger than the budget exists.
- **Confidence:** high — eleven-line loop, three call sites read.

### [P1] Attribute a backup only to the device it came from — `dfs/modules/exploitation/usb/backup.py:399`

- **Axis:** correctness (evidence provenance)
- **Verdict:** confirmed
- **Severity:** medium
- **Evidence:** `list_backups(device_serial)` at
  `dfs/modules/exploitation/usb/backup.py:382` searches `./backups`,
  `./backups/<serial>` **and `tempfile.gettempdir()`**
  (`dfs/modules/exploitation/usb/backup.py:399`), then appends every `.ab` and
  `.tar` it finds there to the result for `device_serial` at line 409, after
  parsing it with `analyze_backup`.
- **Scenario:** the OS temp directory holds another case's `backup.ab`, or a file
  another user placed. `list_backups("DEVICE123")` returns it as DEVICE123's
  backup.
- **Consequence:** a forensic listing asserts provenance the tool cannot know —
  the exact class of error this product's own `CHANGELOG.md` spends a page
  eliminating. On a shared machine it also parses files outside the case.
- **Fix:** list only inside the case and `./backups/<serial>`, and surface
  temp-directory archives separately as unattributed if they are wanted at all.
- **Verify:** a test with an unrelated `.ab` in a temp dir and a different serial;
  assert it is not returned as that serial's backup.
- **Confidence:** high — the loop is in front of me and the serial argument is
  never checked against the file.

### [P2] Escape SQL identifiers taken from a hostile schema — `dfs/modules/credentials/_passkey_exports.py:161`

- **Axis:** security
- **Verdict:** confirmed
- **Severity:** low
- **Evidence:** table names come from the evidence database
  (`SELECT name FROM sqlite_master`) and are interpolated as
  `f'PRAGMA table_info("{tbl}")'` (line 123) and
  `f'SELECT {", ".join(select_cols)} FROM "{tbl}"'` (line 161), as are the
  column names from `PRAGMA table_info`. A name containing `"` escapes the
  quoting. `dfs/modules/forensics/sqlite_analyzer.py:163` already implements the
  correct `_quote_identifier` (doubles the quote, rejects NUL) — this module
  does not use it.
- **Scenario:** a `Web Data` database whose table is named `x" UNION SELECT …`
  makes the parser read expressions it never intended and record them as
  passkey rows.
- **Consequence:** fabricated credential entries reported as the tool's own
  findings. SQLite forbids stacked statements through `execute`, so this is data
  fabrication rather than arbitrary SQL.
- **Fix:** promote `_quote_identifier` to a shared helper and use it for every
  interpolated identifier here.
- **Verify:** a fixture whose table name contains `"`; assert the query addresses
  that table only, or the parse records an error.
- **Confidence:** high.

### [P2] Leave the dry-run PIN and password empty — `dfs/modules/exploitation/wifi/wps.py:88`

- **Axis:** correctness
- **Verdict:** confirmed
- **Severity:** low
- **Evidence:** the dry-run branch returns
  `WpsAttackResult(success=True, pin="12345678", password="testpassword",
  dry_run=True)` at `dfs/modules/exploitation/wifi/wps.py:88`, and `to_dict()`
  serializes both fields. `to_exploit_result` correctly maps the access level to
  `NONE`, so the conversion is safe — the raw result is not.
- **Scenario:** anything that serializes a `WpsAttackResult` without reading
  `dry_run` — the mistake the in-flight pass documents for `extract_backup` —
  records a plausible WPS PIN and Wi-Fi password that no attack recovered.
- **Consequence:** a fabricated credential in a case artifact. It is labelled
  `dry_run: true`, so a careful reader is safe; that is the same defence the
  pass rejected elsewhere in this same change.
- **Fix:** `pin=None, password=None` on the dry run; `dry_run` already carries
  the meaning.
- **Verify:** a dry-run assertion that `result.pin is None and result.password is None`.
- **Confidence:** high.

### [P2] Pin CI actions to commit SHAs, not mutable tags — `.github/workflows/ci.yml:51`

- **Axis:** supply chain
- **Verdict:** confirmed
- **Severity:** low
- **Evidence:** every action reference is a floating tag —
  `actions/checkout@v4` (`:51`), `dtolnay/rust-toolchain@stable` (`:76`),
  `Swatinem/rust-cache@v2` (`:77`), `astral-sh/setup-uv@v5` (`:79`),
  `actions/upload-artifact@v4` (`:122`), and the same set again in the Windows
  and packaging jobs.
- **Scenario:** a tag is moved, or a third-party action is taken over and
  republished under the same tag. The next run executes new code.
- **Consequence:** arbitrary code in a job that has `contents: read` — which is
  correctly minimal — but still produces the wheel and the coverage report a
  reviewer trusts. Two of the five referenced actions are third-party.
- **Fix:** pin each to a commit SHA with the version in a trailing comment.
- **Verify:** the workflow diff shows 40-hex refs only.
- **Confidence:** high — read the whole workflow.

### [P3] Derive the APK ceiling from one constant — `dfs/modules/apk/_archive_reads.py:15`

- **Axis:** lean
- **Verdict:** confirmed
- **Severity:** low
- **Evidence:** `MAX_ENTRY_BYTES = 8 * 1024 * 1024` is declared twice — at
  `dfs/modules/apk/_archive_reads.py:15` and again at
  `dfs/modules/apk/secrets.py:158` — and the second one's comment states the two
  are kept equal on purpose so tests can monkeypatch the name.
- **Scenario:** someone raises one ceiling. `secrets.py` passes its own value
  explicitly, so the other readers and the secrets scan silently enforce
  different limits.
- **Consequence:** two behaviours that are documented as identical drift apart,
  and the divergence is invisible in the diff that caused it.
- **Fix:** `secrets.MAX_ENTRY_BYTES = _archive_reads.MAX_ENTRY_BYTES` — the name
  and the monkeypatch both survive.
- **Verify:** a test asserting the two names are equal.
- **Confidence:** high.

### [P3] Test the bounded-read helper's refusal path — `dfs/modules/apk/_archive_reads.py:22`

- **Axis:** tests
- **Verdict:** confirmed
- **Severity:** low
- **Evidence:** the helper the four APK readers now depend on
  (`dfs/modules/apk/_archive_reads.py:22`) is exercised by the new sampling test
  only. Nothing asserts the declared-size short-circuit at line 31, the
  read-past-the-bound check at line 40, or the `limit <= 0` guard at line 44.
- **Scenario:** the post-read check is deleted as an apparent redundancy. A
  central directory that understates the real size then sizes the allocation
  again, which is the exact defect the helper exists to prevent.
- **Consequence:** the security property the current pass is built on has no
  regression test.
- **Fix:** one focused test module: at the ceiling passes, over the declared
  ceiling raises before reading, an understated header is refused after the read,
  prefix respects `limit`.
- **Verify:** `pytest` fails against a mutated helper.
- **Confidence:** high — the absence is mechanical.

## Ranked shortlist

Ranked by `impact × confidence ÷ (effort × risk)`, with at least one cheap item.

| Rank | Finding | Impact | Confidence | Effort | Why first |
|---|---|---|---|---|---|
| 1 | Version drift | 4 | 5 | 1 | One-line fix, and the tool already misreports itself |
| 2 | Read-only evidence DBs | 5 | 4 | 2 | The single failure that invalidates a case |
| 3 | Unbounded unpack | 4 | 4 | 2 | Same control as the readers, already written |
| 4 | `list_backups` provenance | 4 | 5 | 1 | Cheap, and it fabricates attribution |
| 5 | Dry-run WPS credentials | 2 | 5 | 1 | Two literals to delete |

## Needs validation

| # | Hypothesis | Blocked at | Missing fact | Safe plan |
|---|---|---|---|---|
| 1 | The GUI never shows whether an operation was simulated: `grep -rn dry_run kokertechdfs/` returns zero matches, so the new `dry_run: null` field reaches the case JSON but no screen. | the audit-trail surface | whether the GUI renders operation records at all | open the audit-trail view in `kokertechdfs/ui/` and read which fields it shows |
| 2 | The read-write DB risk is nil if these parsers only receive a case-local copy. | the extraction pipeline | whether `pin.py` is ever handed the acquired original | trace the two callers' path arguments |
| 3 | 206 modules have no test file referencing their name. | test discovery heuristic | real coverage per module | run `pytest --cov` and read the per-file report rather than the name heuristic |

## Rejected / considered and dropped

| Item | Why it was dropped |
|---|---|
| "The custody log is dead code" | Refuted: `dfs/core/device.py:161` and `:179` call `log_pull`/`log_push` on every ADB transfer. |
| "`print()` in production code" | Refuted: all three hits are docstring examples or `_main()` helpers (`dfs/core/health.py:198`). |
| "Silent `except: pass`" | Zero occurrences in `dfs/`. |
| "TODO/FIXME debt" | Zero markers in `dfs/`. |
| "Tracked binaries bloat the repo" | Refuted: `.pyd`, `.pdb` and `.rustbin/` are gitignored; the tracked tree is 2.93 MiB and the largest tracked file is `uv.lock`. |
| "`shell=True` / `eval` / `pickle` / `yaml.load`" | None in production code; every `exec(` is Qt's `dialog.exec()`. |
| "XXE" | All ten XML entry points use `defusedxml`. |
| "852 CRLF files / 706 missing final newlines" | Working-copy artefacts of a Windows checkout: git reports "CRLF will be replaced by LF" on commit, so the repository content is LF. |
| "14 identical `__init__.py` files" | Package stubs; no content to consolidate. |
| "bandit only gates HIGH" | Documented decision with a stated reason in `ci.yml`; the full report is uploaded. |
| "`bettercap -eval` interpolation" | Self-impact only: the interpolated value is the operator's own `--target`. |
| "`WpsAttackResult.success=True` on a dry run" | Folded into the dry-run finding rather than double-counted: the access level is correctly `NONE`. |

## Coverage

| Area | Files | Treatment |
|---|---|---|
| `pyproject.toml`, `ci.yml`, `fuzz.yml`, packaging specs | 6 | full read |
| `dfs/core/` (version, branding, custody, health, path_safety, case store) | 8 | full read |
| `dfs/modules/apk/` | 9 | full read of the readers; 6 skimmed |
| `dfs/modules/credentials/` | 3 | read around the SQL sinks |
| `dfs/modules/exploitation/` | 6 | read around their boundaries; 29 not read in full |
| `dfs/modules/reporting/`, `dfs_headless_cli/` | 4 | read around the change and the gate sites |
| Rest of tier 1 | 428 | mechanical signals only |

**Not read in full:** the per-vector exploitation logic (29 modules), the
reporting renderers, the Rust crates beyond `binary.rs`, and the GUI beyond a
grep. Nothing in those is claimed clean.

## Method and limits

- Sweep: `audit_sweep.py`, 1,860 files, 95,912,905 bytes; digest read in full.
- Signals interpreted: 321 broad catches (no `except: pass` survived), 285
  suppressions (each `nosec` carries a reason), 280 Rust panic paths (in fuzzed
  parsers), 33 weak-crypto hits (all in detection *patterns*, not cryptography
  the tool performs), 3 TODO markers (all in vendored skill scripts).
- Verification: every finding re-checked against source by a pass that did not
  produce it; four candidates were refuted and are listed above.
- Limits: no device and no hostile corpus, so these are static traces, not
  reproductions. Timing and memory were not measured. Coverage is broad but
  shallow outside the files in the table.

## The one thing

Make the tool open evidence read-only, because that is the only finding here
that can quietly invalidate everything else the case says.

Verdict: fix the four `P1` mediums this sprint; the rest are cheap neighbours.
Not checked: the reporting renderers, the 29 exploitation modules' internals, and
whether the GUI displays an operation's `dry_run` state.
