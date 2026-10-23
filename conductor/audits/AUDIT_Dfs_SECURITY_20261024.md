# Audit: Dfs — security — 2026-10-24

**Scope:** the whole repository, with the changed worktree read in full. Excluded:
generated output (`.venv*`, `target`, `build`, `dist`, caches), which the sweep
confirmed is machine output.
**Source ref:** `1245cfd` on `main`; worktree **dirty** (46 files). The review is of the
worktree as it stands.
**Load assumed:** a single examiner on a workstation; device data, archives and
databases are attacker-controlled input; the case workspace is the asset to protect.
**Method:** threat model → surface map from source → candidate ledger → targeted
execution of two candidates → static trace for the rest → independent re-read of each
survivor → `check_citations.py`.

## Executive summary

| Severity | Count |
|---|---|
| critical | 0 |
| high | 0 |
| medium | 3 |
| low | 1 |

**Recommendation:** fix the three medium findings before the next release. There is no
remote attack surface here: the defects are integrity and audit-trail failures, not
code execution.
**Coverage:** 26 changed source files read in full, 60 read around their claims.
**Confidence:** high for the read scope; the WiFi capture path is static only (no
`airodump-ng`/`tshark` on this host).

## Threat model (repository-scoped)

- **Components:** Python engine (`dfs/`), Rust extension (`dfs-core/`), Click CLI
  (`dfs_headless_cli/`), PySide6 GUI (`kokertechdfs/`), Rust TUI (`dfs-tui/`),
  PowerShell wrapper.
- **Entry points:** device output over ADB (shell text, pulled files), archives
  (APK, `.tar`, `.ab`), SQLite databases, pcap files, XML/JSON artifacts, and CLI/GUI
  arguments. The GUI is local; there is no network listener.
- **Attacker capabilities considered:** malicious file or archive handed to the
  examiner; hostile database contents; a compromised or booby-trapped app/backup on
  the device under examination; a local user on the workstation.
- **Trust boundaries:** device/file input → parsers; parser output → case store;
  case store → report and GUI; action → authorization log.
- **What matters here:** evidence integrity and attribution. A forensic tool's
  security property is that what it reports is what it read. A parser that reports
  "nothing found" for input it could not read defeats that property more thoroughly
  than a crash would.
- **Stated policy:** `AGENTS.md` rule 4 makes failure distinguishable from absence a
  central correctness rule; `CHANGELOG.md` `[Unreleased]` records the same intent.

## Findings

### [P2] A keystore database that cannot be read becomes "this device has no keys" — `dfs/modules/credentials/_keystore_inventory.py:85`

- **Axis:** security (evidence integrity)
- **Verdict:** confirmed
- **Locations:** `entrypoint` `dfs/modules/credentials/keystore.py:52` (pulled device
  file) · `root_control` `dfs/modules/credentials/_keystore_inventory.py:85` · `sink`
  `dfs/modules/credentials/keystore.py:54` (inventory built with an empty
  `key_entries`).
- **Evidence:** the parser ends with `except Exception: return []`. Its caller wraps
  the call in a `try` whose handler only writes a debug line, and the returned
  inventory carries no field that could say the read failed.
- **Scenario:** a `keystore2.sqlite` that is truncated mid-page, or copied while the
  device was writing it. Executed: header plus 200 zero bytes → `[]`, no exception.
- **Consequence:** the report and the GUI state that no hardware-backed keys exist.
  Whoever relies on that concludes the device stores its keys elsewhere, or nowhere.
- **Fix:** return a status, or accept an `AcquisitionLog` as
  `parse_passkeys_from_sqlite` already does, and carry the failures on
  `KeystoreInventory`.
- **Verify:** corrupt-database test asserting a recorded failure and a non-`empty`
  status.
- **Priority:** P2 · **Confidence:** high — reproduced with a crafted input.
- **Counterevidence considered:** the caller raises `DeviceError` when *both* listings
  and key entries are empty, which covers a device with no keystore at all. It does
  not cover the case where the directory listing succeeds and the database read
  fails, which is the common rooted-device case.
- **Fingerprint:** `1f8935e1`

### [P2] Case integrity that failed to compute is displayed as a clean case — `kokertechdfs/ui/manifest_viewer.py:101`

- **Axis:** security (evidence integrity), UI
- **Verdict:** confirmed
- **Locations:** `root_control` `kokertechdfs/ui/manifest_viewer.py:101` · `sink`
  `kokertechdfs/ui/manifest_viewer.py:466`.
- **Evidence:** `except Exception: self._integrity = {}` followed by
  `summary.get("verified_count", 0)` for every metric. The failure path and the
  "nothing to verify" path produce the same widget.
- **Scenario:** a case directory on a network share or with a half-written manifest;
  `case_integrity_report` raises and the Integrity tab shows zeros with the success
  colours.
- **Consequence:** the strongest positive statement the product can make — zero
  modified, zero missing — is produced by the branch that knows nothing. An examiner
  who signs off on that tab has signed off on a computation that never ran.
- **Fix:** three states (`ok`, `unavailable`, `not loaded`); render `unavailable` as a
  warning and suppress the numeric table.
- **Verify:** GUI test with `case_integrity_report` patched to raise; assert the
  warning is present and the numbers are absent.
- **Priority:** P2 · **Confidence:** high — read the whole path.
- **Fingerprint:** `2eaeeac3`

### [P2] The authorization record for a high-risk action can fail without a word — `kokertechdfs/ui/module_window.py:577`

- **Axis:** security (audit trail)
- **Verdict:** confirmed
- **Locations:** `entrypoint` `kokertechdfs/ui/module_window.py:570` · `root_control`
  `kokertechdfs/ui/module_window.py:577` · `sink` `kokertechdfs/auth_log.py:161`.
- **Evidence:** `except Exception: pass  # best-effort; never block the UI`, immediately
  before `self.action_finished.emit(action_id, result)`.
- **Scenario:** read-only case directory, full disk, or a log file locked by another
  process, during a confirm-gated action.
- **Consequence:** the case bundle ships without the record that the action was
  authorized, and the operator was never told. The absence of a record is
  indistinguishable from an action that never happened — the property the log exists
  to provide.
- **Fix:** report the failure (status bar + result field) and keep the action result.
  "Never block the UI" must not mean "never say".
- **Verify:** patch `append_auth_record` to raise and assert the operator sees an error
  and the result carries the failed write.
- **Priority:** P2 · **Confidence:** high — read the whole path.
- **Fingerprint:** `5334bfe5`

### [P3] A crafted `.tar` backup is extracted with no byte budget — `dfs/modules/exploitation/usb/backup.py:272`

- **Axis:** security (resource exhaustion)
- **Verdict:** confirmed
- **Locations:** `entrypoint` `dfs/modules/exploitation/usb/backup.py:271` ·
  `root_control` missing at `:272` · `sink` `dfs/modules/exploitation/usb/backup.py:294`.
- **Evidence:** member names are validated and non-files skipped, then
  `shutil.copyfileobj` writes each member whole. No declared-size check, no running
  total. `dfs/core/path_safety.py:67` grew both controls for APK extraction in this
  same change.
- **Scenario:** a backup archive presented as evidence with one multi-gigabyte member.
- **Consequence:** the case volume fills; the failure surfaces as an `OSError` from an
  arbitrary write, not as "this archive exceeded its budget". The examiner loses the
  extraction and may lose unrelated case files.
- **Fix:** share the bounded copy used by `safe_extract_zip` and apply the same two
  limits.
- **Verify:** test with a member over a small injected cap; assert refusal and no
  oversized partial file.
- **Priority:** P3 · **Confidence:** high — read the whole path.
- **Fingerprint:** `6df9e121`

## Needs validation

| # | Hypothesis | Blocked at | Missing fact | Safe plan | Linked evidence |
|---|---|---|---|---|---|
| 1 | The authorization log is created with default permissions (0644 on POSIX, inherited ACL on Windows) while neighbouring stores use `0600`/`0700` | `kokertechdfs/auth_log.py:165` | whether the deployment is a shared multi-user workstation or a single-analyst laptop | check the ACL of `<case>/logs/auth.jsonl` in a real case and compare with `dfs/core/http.py:84`; no live probe needed | action ids, redacted serials and operator names are in that file; `dfs/core/security.py:22` sets `0700` for its directory |

## Rejected / considered and dropped

| Item | Why it was dropped |
|---|---|
| Command injection via `subprocess` | No `shell=True`; every call is an argv list with a `nosec B603` reason. Verified across the 45 exploitation call sites. |
| SQL injection through table names in `dfs/modules/extraction/_browser_common.py:24` and `dfs/modules/extraction/messaging.py:94` | No production caller for either helper (`_table_columns(` appears only in the definitions and one test). Unreachable, so no boundary is crossed today. |
| Path traversal in archive extraction | `validate_archive_member` rejects absolute paths, drive letters, `..` components and colon-leading components; `ensure_child_path` resolves and re-checks containment. Exercised with `../../escaped.txt` — refused, nothing written. |
| Zip-bomb through APK entries | Bounded now: declared-size check plus a chunked read in `read_entry_capped` (`dfs/modules/apk/_archive_reads.py:22`), and the extractor in `dfs/core/path_safety.py:67`. |
| Deserialization (`pickle`, `yaml.load`, `marshal`) | None in production code. |
| XXE | All XML entry points use `defusedxml`. |
| Rust memory safety | No `unsafe` block reachable from parser input; casts in `pcap.rs`/`network.rs` are bounded by preceding length checks. |
| Evidence database rewritten by SQLite journal recovery | The parsers now open `mode=ro` (`dfs/core/sqlite_io.py:19`); `immutable=1` was deliberately not used because it would hide committed WAL data. |
| Secret values reproduced in this report | None; locations only. |

## Coverage

| Area | Files | Treatment |
|---|---|---|
| Diff under review (security-relevant hunks) | 14 | full |
| Device-data parsers (credentials, apk, extraction, forensics) | 18 | full or read around the claim |
| Exploitation modules (subprocess surface) | 45 | sites enumerated by search; 6 read |
| GUI (state, logging, error paths) | 6 | read around the claim |
| Rust crate (FFI, casts, locks) | 8 | read around the claim |
| Case store / custody / crypto | 7 | skimmed |
| Report renderers, TUI | — | not read |

Not read: the report renderers and the TUI. Nothing in this report claims they are
clean.

## Method and limits

- **Sweep:** 1,877 files, 95.9 MB; signal counts for secrets, suppressions, unsafe
  blocks, duplicate bytes and debug leftovers.
- **Validation:** two candidates reproduced with crafted local inputs (corrupt
  database; traversal and `..` member names), all others by source trace. No
  sanitizer or debugger was needed: every finding is a control-flow or reporting
  defect, not memory unsafety.
- **Execution safety:** all probes ran in a temporary directory under the system temp
  dir, with no network and no device access.
- **Limits:** no Android device, no `airodump-ng`/`tshark`, so the WiFi capture path is
  static. The GUI findings were read from source, not driven on screen. No live
  endpoint or production data was contacted.

## The one thing

Make the three "could not read it" paths say so — keystore parser, integrity tab and
authorization write. They are one theme, and they are the product's whole claim.

Verdict: no exploitable boundary defect found; fix the three integrity/audit-path
mediums before release.
Not checked: live device behaviour and anything requiring monitor-mode capture
tooling.
