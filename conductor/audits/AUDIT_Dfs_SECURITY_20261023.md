# Audit: Dfs — security — 2026-10-23

**Scope:** the two untrusted-input trees and the control that gates them —
`dfs/modules/exploitation/` (45 files, 14,875 lines), `dfs/modules/apk/`
(17 files, 3,473 lines), `dfs/core/path_safety.py`, and the 25 authorization
gates in `dfs_headless_cli/exploit/`. Excluded: the GUI and TUI shells (no
handler in either crosses these boundaries — see Limits), `dfs-core/` (Rust
parsers, already fuzzed), and the reporting layer.
**Source ref:** `1245cfd` on `main`; worktree dirty (31 files, the in-flight
"failure is not an empty result" pass, which this audit reads as part of the
tree).
**Load assumed:** one examiner on their own workstation, analysing artifacts
copied off devices they are authorised to examine. The adversary in this model
controls the *device and its files*; they do not control the analyst's machine.
**Method:** full-tree mechanical sweep (`audit_sweep.py`, 1,859 files) then a
targeted hunt across surface × boundary × attack class, source-trace of each
candidate to its sink, and an independent refutation pass over every proposed
finding. Fifteen candidates were traced; four survived; eleven were rejected
with the refuting line recorded below.

## Executive summary

| Severity | Count |
|---|---|
| critical | 0 |
| high | 0 |
| medium | 2 |
| low | 1 |

**Recommendation:** fix both mediums in this sprint. Neither is remotely
reachable and neither is a code-execution bug; both damage the thing this
product exists to produce — evidence that is intact and findings that are the
tool's own.
**Coverage:** 62 files in the named trees; 18 read in full, 15 read in part
around their trust boundary, 29 not read in full (listed).
**Confidence:** high for the read scope; this is a scoped run, not an exhaustive
one, and the coverage table says exactly where it stops.

## What this project does

Dfs is an offline Android forensics engine. It takes an APK or a device
acquisition and produces findings for a case: secrets, wallet addresses — and,
under an explicit authorization scope, exploitation operations. Two things are
untrusted by construction: the APK archive (a zip of arbitrary bytes) and
anything read off the device (SQLite databases, XML, adb output). The controls
that matter are therefore path containment, read-only handling of evidence, and
resource bounds on attacker-declared sizes.

## Findings

### [P1] Open evidence databases read-only, or not at all — `dfs/modules/credentials/pin.py:52`

- **Axis:** security (evidence integrity)
- **Verdict:** confirmed
- **Severity:** medium
- **Locations:** entrypoint `dfs/modules/credentials/pin.py:52`;
  sibling `dfs/modules/credentials/pin.py:97`,
  `dfs/modules/credentials/_keystore_inventory.py:25`;
  concrete_implementation `dfs/modules/credentials/_passkey_exports.py:111`.
- **Evidence:** the locksettings and keystore parses call
  `sqlite3.connect(str(db_path))` with no URI mode, which opens the file
  **read-write**. The passkey reader tries the correct form first —
  `sqlite3.connect(f"file:...?mode=ro", uri=True)` at
  `dfs/modules/credentials/_passkey_exports.py:108` — then falls back to
  `sqlite3.connect(str(p))` at `dfs/modules/credentials/_passkey_exports.py:111`
  when that fails. The rest of the tree already knows the right pattern:
  `dfs/core/_case_store.py:983` builds `?mode=ro`.
- **Scenario:** a device exports a `locksettings.db` carrying a stale hot
  journal (a crashed write). The read-only open refuses it ("attempt to write a
  readonly database"), the fallback opens it read-write, and SQLite's journal
  recovery rewrites the file during analysis. Nothing tells the examiner.
- **Consequence:** the artifact no longer hashes to what was acquired, so the
  chain of custody breaks on a file the tool said it merely read. On a
  cleanly-closed database the impact is smaller — SQLite may still create a
  `-wal`/`-shm` beside the evidence — but the write path is the same.
- **Fix:** use the `file:…?mode=ro&immutable=1` URI everywhere, and delete the
  read-write fallback: a database that cannot be opened read-only is a recorded
  acquisition failure, not a reason to open it for writing.
- **Verify:** a test that opens a fixture DB through each parser with the file
  mode set to `0o444` and asserts the parse still succeeds and the file's
  mtime/hash are unchanged; a second fixture with a hot journal asserts
  `status` is a failure rather than a silent rewrite.
- **Confidence:** high — read all three call sites; the `mode=ro` control exists
  in the same tree and is simply not used here.

### [P1] Bound what an APK unpack writes to disk — `dfs/core/path_safety.py:58`

- **Axis:** security (resource limits)
- **Verdict:** confirmed
- **Severity:** medium
- **Locations:** sink `dfs/core/path_safety.py:71`;
  reachable entrypoint `dfs/modules/apk/_decompile_tools.py:55`,
  `dfs/modules/apk/_decompile_tools.py:75`,
  `dfs/modules/apk/_decompile_tools.py:110` via
  `dfs/modules/apk/_decompile_archive.py:49`.
- **Evidence:** `safe_extract_zip` validates every member name (path traversal
  is correctly refused) and then streams it with
  `shutil.copyfileobj(source, handle)` at `dfs/core/path_safety.py:71`. There is
  no per-entry ceiling, no total-bytes budget and no entry-count cap. The APK
  read path was just given exactly such a ceiling
  (`dfs/modules/apk/_archive_reads.py:15`, 8 MB per entry); the write path was
  not.
- **Scenario:** an APK whose central directory declares a few entries that
  expand to tens of gigabytes each. `unpack_archive` writes them into the case
  output directory until the volume fills.
- **Consequence:** disk exhaustion part-way through an acquisition, with the
  case directory already partly written and the tool's own reports competing for
  the same volume. Recovery means deleting case data.
- **Fix:** give `safe_extract_zip` the same two controls the readers now have —
  refuse a declared size over a ceiling without allocating it, and stop with a
  recorded error once a total budget is spent — then report the skipped members
  the way `_code_signals` now reports a sampled entry.
- **Verify:** a fixture APK with a member declaring 10 GB; assert `unpack`
  returns a failure naming the ceiling, and that no file larger than the budget
  exists in the output directory.
- **Confidence:** high — the loop is eleven lines and I read all three call
  sites that reach it.

### [P2] Quote SQLite identifiers taken from a hostile schema — `dfs/modules/credentials/_passkey_exports.py:161`

- **Axis:** security (injection)
- **Verdict:** confirmed
- **Severity:** low
- **Locations:** sink `dfs/modules/credentials/_passkey_exports.py:161` and
  `dfs/modules/credentials/_passkey_exports.py:123`;
  the correct control `dfs/modules/forensics/sqlite_analyzer.py:163`.
- **Evidence:** table names come straight from the evidence database
  (`SELECT name FROM sqlite_master`), then land inside an f-string:
  `f'PRAGMA table_info("{tbl}")'` and `f'SELECT {", ".join(select_cols)} FROM "{tbl}"'`.
  Column names from `PRAGMA table_info` are interpolated the same way. A name
  containing a double quote breaks out of the quotation. This tree already has
  the right helper — `_quote_identifier` doubles the quote and rejects a NUL —
  but only `dfs/modules/forensics/sqlite_analyzer.py` uses it.
- **Scenario:** a hostile `Web Data` database with a table named
  `x" UNION SELECT ...` (or simply `x""`); the parser's query reads
  attacker-chosen expressions and records them as passkey rows.
- **Consequence:** fabricated entries in a credential report — a finding the
  tool reports as its own. SQLite does not allow stacked statements through
  `execute`, so this is data fabrication, not arbitrary SQL execution.
- **Fix:** move `_quote_identifier` into the shared SQLite helper and use it for
  every interpolated table and column name in this module.
- **Verify:** a fixture DB with a table name containing a `"`; assert the query
  still addresses only that table and that the parse records an error rather
  than reading a foreign table.
- **Confidence:** high — the interpolation and the escaping helper are both in
  front of me.

## Needs validation

| # | Hypothesis | Blocked at | Missing fact | Safe plan | Linked evidence |
|---|---|---|---|---|---|
| 1 | The integrity impact in the first finding is nil if these parsers only ever run on a copy made inside the case directory. | the extraction pipeline that supplies `db_path` | whether `pin.py`/`_keystore_inventory.py` are ever handed the acquired original | trace the two callers' path arguments from the extraction pipeline; if it is always a case copy, downgrade to `low` | `dfs/modules/credentials/pin.py:52` |
| 2 | The GUI and TUI dispatch exploitation through the same authorization scope the CLI uses, so the 25/25 CLI gate result carries over. | `dfs/core/execution_policy.py` | whether the GUI path re-validates or trusts a previously-created scope | read `execution_policy.py` end to end and compare against `dfs/modules/exploitation/authorization.py:213` | `dfs_headless_cli/exploit/usb.py:55` |
| 3 | A local unprivileged process could win a race for the fixed `/tmp/capture.cap` name used by the handshake dry-run result. | whether the name is ever written outside a dry run | how `_start_capture` names the real capture file | check whether the real path uses `mkstemp`; the dry-run branch returns the fixed name only in a simulation | `dfs/modules/exploitation/wifi/handshake.py:139` |

## Rejected / considered and dropped

| Item | Why it was dropped |
|---|---|
| Command injection through `subprocess` | No `shell=True` in the tree, and every call passes an argv list (`nosec B603` with a reason at each site). Verified across all 45 exploitation modules. |
| XXE through APK or device XML | All ten XML entry points import `defusedxml.ElementTree`; none use `xml.etree`, `minidom` or `lxml`. |
| `eval` / `exec` / `pickle` / `yaml.load` on untrusted input | None in production code; every apparent `exec(` hit is Qt's `dialog.exec()`. |
| Unauthenticated HIGH/CRITICAL exploitation | All 25 command sites call `validate_operation` before acting, and `validate_operation` returns "requires --lab-mode" for HIGH/CRITICAL without a lab scope (`dfs/modules/exploitation/authorization.py:250`). 25 gates for 25 operations. |
| SQL injection in `_keystore_inventory.py:46` | Refuted: the interpolated values are a whitelist of literals (`"sec_level"`, `"security_level"`, `"NULL"`), not database content. |
| `bettercap -eval` string interpolation at `dfs/modules/exploitation/hotspot/mitm.py:292` | The interpolated `target_ip` is the operator's own `--target` argument, so the principal injecting is the one who runs it — self-impact only, not a boundary crossing. Worth a validation note, not a finding. |
| Predictable APK temp file | Refuted: `NamedTemporaryFile` (mkstemp-backed) plus `chmod 0o600` plus an exit-time cleanup registry (`dfs/modules/apk/device_pull.py:127`). |
| Path traversal in tar/zip extraction | Refuted: `validate_archive_member` + `ensure_child_path` on both the zip and tar paths, with a traversal test on each. |
| Zip bomb through the APK *readers* | Refuted for reads: every reader now goes through `_archive_reads` with a declared-size short-circuit and a bounded read. The write path is the finding above. |
| "The `--lab-mode` gate is advisory because the CLI can pass `--lab-mode` itself" | The gate is an operator-attestation, and the model here has no second principal to protect. Documented behaviour, not a violation. |

## Coverage

| Area | Files | Treatment |
|---|---|---|
| `dfs/modules/apk/` (17 files) | 11 | full read of the readers (`_code_signals`, `secrets`, `_decompile_dex`, `_decompile_inspection`, `_decompile_archive`, `device_pull`, `_archive_reads`, `decompile`, `_manifest_components`, `path_safety`) |
| `dfs/modules/apk/` remainder | 6 | skimmed (signing, reporting glue) |
| `dfs/modules/exploitation/authorization.py` | 1 | full read |
| `dfs/modules/exploitation/usb/backup.py` | 1 | full read |
| `dfs/modules/exploitation/hotspot/mitm.py`, `wifi/handshake.py`, `wifi/rogue_ap.py` | 3 | read around their subprocess sinks |
| `dfs/modules/credentials/` (`pin.py`, `_keystore_inventory.py`, `_passkey_exports.py`) | 3 | read around their SQL sinks |
| `dfs_headless_cli/exploit/` | 7 | gate sites and their surrounding commands |
| Bluetooth/wifi/hotspot/zeroclick internals | 29 | **not read in full** — searched for the dangerous sinks (subprocess, eval, temp files, secrets in logs) with full-tree coverage, but their logic was not read line by line |

**Not read:** the bodies of 29 exploitation modules (per-vector attack logic,
payload construction, CVE intel). The sink sweep covered them; their control
flow did not.

## Method and limits

- Sweep: `audit_sweep.py` over 1,859 files (482 tier-1, 95,898,747 bytes).
- Hunt: targeted ripgrep across the two trees for subprocess/`shell=True`,
  archive extraction, XML parsers, SQL building, temp files, `eval`/`exec`/
  `pickle`, and every authorization gate.
- Verification: each surviving finding re-checked by a pass that did not produce
  it; three of four survived unchanged, one (`_keystore_inventory` SQL) was
  refuted and moved to the rejected table.
- **Limits:** no device and no hostile corpus, so nothing here was reproduced
  beyond reading — the two `medium` findings are static traces, not crashing
  proofs. No timing or memory measurement. The exploitation modules that were
  not read in full could hold a finding this run would miss; that is the one
  place where "not found" must not be read as "clean".

## The one thing

Make read-only the only way this tool opens an evidence database — the control
already exists in the tree, and getting it wrong is the one failure that
invalidates everything else the case says.

Verdict: fix both `P1` mediums before the next release; the SQL quoting is a
cheap `P2` to carry with them.
Not checked: the GUI/TUI dispatch path through `execution_policy.py`, and the
29 exploitation modules not read in full.
