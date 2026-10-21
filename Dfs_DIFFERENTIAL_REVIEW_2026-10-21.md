# Dfs — Differential Security Review (working tree vs `9a094be`)

**Profile:** quick, scoped, security-focused (Trail of Bits `differential-review`)
**Source ref:** `HEAD 9a094be` + dirty working tree (`git diff`: 51 files, +1852/−1118; 11 untracked test files)
**Review date:** 2026-10-21
**Execution boundary:** source reading plus local fixtures. No device, network, or production endpoint was contacted. Every reproduction below ran in this workspace against synthetic case directories.

---

## 1. Executive summary

| Severity | Count |
|----------|-------|
| 🔴 CRITICAL | 0 |
| 🟠 HIGH | 1 |
| 🟡 MEDIUM | 3 |
| 🟢 LOW | 0 |

**Overall risk:** HIGH for the evidence-integrity surface, MEDIUM elsewhere.
**Recommendation:** **CONDITIONAL** — do not ship the integrity-report change until D-1 and D-2 are fixed; they make a *missing* or *corrupt* audit trail read better than it is, on the exact path this change set was hardening.

**Key metrics:**
- Files analysed: 22/22 production files changed (100%); 51 files total including tests.
- Confirmed findings: 4 (1 high, 3 medium) — each reproduced locally.
- Unresolved leads: 0 (the pcap raw-text skip lead was measured and dismissed — §4, D-5).
- Changed code without a covering test: 2 of the 4 findings (`LockBypass` dry-run access level; auth-log legacy bypass).
- Security regressions introduced by this change set: 2 (D-1, D-2). Pre-existing and now inconsistent: 2 (D-3, D-4).

**Status (2026-10-21, after the report):** D-1, D-2, D-3 and D-4 are fixed in the
working tree with tests written failing first — `tests/unit/test_case_event_chain.py`,
`tests/unit/test_case_store.py`, `tests/gui/test_auth_log.py`,
`tests/unit/test_usb_lock_bypass_paths.py`. Re-running the reproductions in §9 now
yields `unavailable` with no store recreated, `invalid` with no exception, `failed`
at index 3, and `AccessLevel.NONE`. D-5 was measured on two real captures: for a
format both readers decode, skipping the scan loses no endpoints; for a link
type neither reader decodes it is the only text source, so a skipped scan now
marks the payload `text_scan: "skipped"` (§4, D-5).

---

## 2. What changed

| Area | Files | Risk | Blast radius | Notes |
|---|---:|---|---|---|
| `dfs/core/_case_reporting.py`, `_case_store.py`, `_case_common.py`, `_case_jobs.py`, `_case_runtime.py` | 5 | **HIGH** | `case_integrity_report` 6 callers; `verify_event_chain` 1 | New event-chain verification, new stored-path resolver, new `JobLogTail` |
| `kokertechdfs/auth_log.py` | 1 | **HIGH** | `append_auth_record` (UI), `read_auth_records` (no production reader) | Case-local audit log + hash chain |
| `dfs/modules/exploitation/**` | 5 | **HIGH** | `LockBypass` 3 call sites; `record_exploit_outcome` 1 | Dry-run labelling, ADB exit-status checks, authorization recording |
| `dfs/modules/network/**` | 3 | MEDIUM | `analyze_pcap` → enrichment + API discovery | Single parse, 64 MiB text-scan cap |
| `dfs/modules/reporting/**` | 2 | MEDIUM | report generation | Digest capture, comparison keying, inventory reuse |
| `dfs_headless_cli/**`, `kokertechdfs/ui/**` | 6 | MEDIUM | TUI callbacks, CLI report, GUI dialogs | Custody artifact registration, auto-exploit gate, honest banners |
| Tests + `CHANGELOG.md` | 21 + 1 | LOW | — | 11 new test files |

**Removed API (verified unused):** `AsyncAdbClient`, `_adb_operations.AdbOperationMixin`, and `AdbClient.disconnect/tcp_port/pull_directory/push_directory/backup/restore`. Searched every non-test Python file: no caller. `CHANGELOG.md:630` records the removal. `dfs/modules/exploitation/adb_tcp/extractor.py` has its *own* `pull_directory`, which is what the earlier grep hits were.

---

## 3. Findings

### 🟠 HIGH — D-1: an integrity report resurrects a deleted audit trail and reports it verified

**File:** `dfs/core/_case_reporting.py:283` → `dfs/core/_case_store.py:183`, `:95`
**Blast radius:** `case_integrity_report` — 6 production callers (report generation, bundle export, CLI `case integrity`, TUI)
**Test coverage:** NO. `tests/unit/test_case_event_chain.py` covers a *deleted row* and an *edited row*; it never removes the store file.

**Description:** `case_integrity_report` opens the store to read the chain:

```python
event_records = CaseStore.open(case_dir).event_chain()
event_verification = verify_event_chain(event_records)
```

`CaseStore.open` is not a read: it `mkdir`s the case directory, initializes the schema, and — when the store is new but `case_manifest.json` exists — **migrates the manifest into a fresh store** and writes a `case.migrated` event (`_case_store.py:183-192`). The report therefore *creates* the audit trail it is verifying, then reports `verified`. `verify_event_chain([])` also returns `{"status": "verified", "event_count": 0}` (`:95`), so even before the recreate the absence of a chain is not distinguished from an intact one.

**Historical context:** the `CaseStore.open` line is added by this change set (the chain was previously written and never checked). The change-set note says a deleted or edited row must be detectable; it is, but only if the store still exists. Deleting the whole file — the simplest tamper — is scored as clean.

**Attack scenario:** an operator (or a process with case-directory access) deletes `<case>/case_store.sqlite3` after performing an action, then hands the case over. The examiner runs the integrity check and the report states the audit trail verified, with one event, rather than reporting that the trail is gone.

**Proof of concept:**

```python
create_case_workspace(case_dir=case, case_id="C-1", examiner="ex", title="t")
register_case_artifact(case_dir=case, path=artifact, category="evidence", source_command="pull")
(case / "case_store.sqlite3").unlink()
report = case_integrity_report(case)
```

Observed:

```
store exists after delete: False
report ok; event_chain_status = verified
store recreated by report: True
new event count: 1
```

**Recommendation:**
1. Read the chain through a non-creating accessor (`CaseStore.exists(case_dir)` already exists) and treat an absent store as `unavailable`, never `verified`.
2. Make `verify_event_chain([])` return `{"status": "unavailable", "event_count": 0, "reason": "no-events"}` so an empty audit trail cannot be a passing verdict.
3. A verification path must not write to the case. Migration belongs to case *open*, not to the integrity check; doing it here also fails on a read-only or bundle-imported case.

---

### 🟡 MEDIUM — D-2: a corrupt audit DB crashes the integrity report instead of returning `invalid`

**File:** `dfs/core/_case_reporting.py:283` (exception escapes `CaseStore.open` / `_initialize_schema`)
**Blast radius:** the same 6 callers; `export_case_bundle` fails outright, so no bundle is produced.
**Test coverage:** NO — no test corrupts the store.

**Description:** with `case_store.sqlite3` present but not a database, `_initialize_schema` raises `sqlite3.DatabaseError`, which `case_integrity_report` does not catch. The caller gets a traceback rather than a verdict, and `export_case_bundle` dies before writing the zip. A tampered-on-disk audit trail is precisely the case the report exists to describe.

**Proof of concept / observed:**

```python
store.write_bytes(b"this is not a sqlite database")
case_integrity_report(case)
# sqlite3.DatabaseError: file is not a database
```

**Recommendation:** wrap the store read in `except (sqlite3.DatabaseError, OSError)` and return `event_chain_status: "invalid"` with the existing audit-trail advisory (or `"unavailable"` if the distinction is wanted). The artifact inventory can still be produced; only the record verdict is unknown. Keep the exception out of `export_case_bundle`.

---

### 🟡 MEDIUM — D-3: one legacy-shaped line disables auth-log chain verification

**File:** `kokertechdfs/auth_log.py:213-222` (`legacy = True`, `if legacy: continue`), `:248-249`
**Blast radius:** `read_auth_records` — no current production reader; the artifact ships in `<case>/logs/auth.jsonl` and is the audit trail a second examiner receives.
**Test coverage:** PARTIAL — `tests/gui/test_auth_log.py:131` reads a wholly-legacy file; nothing tests a legacy line *in front of* a tampered chain.

**Description:** the first record without `entry_hash`/`prev_hash` sets `legacy = True`, and every later record is then accepted **without any hash check**:

```python
if not stored_hash or stored_prev is None:
    legacy = True
    records.append(record)
    continue
if legacy:
    records.append(record)  # no prev_hash or entry_hash check from here on
    continue
```

The file is then reported as `status="legacy"`, `broken_at=None`. A single forged line at the top of the file therefore converts a detected tamper into a benign "legacy" read.

**Proof of concept / observed:**

```
clean: ok
tampered, no legacy line: failed 2
tampered + legacy line: legacy broken_at= None records= 4
```

**Recommendation:** decide the verdict per record, not per file. A legacy line may restart the chain (as `_last_entry_hash` already does for appends) but must not skip verification for records that *do* carry hashes: verify every hashed record against the previous hashed record, and report `legacy` only when no hashed record exists at all. Alternatively return `status="failed"` with `error="chain interrupted by a pre-chain record"` for mixed files.

---

### 🟡 MEDIUM — D-4: a USB lock-bypass dry run still claims shell access

**File:** `dfs/modules/exploitation/usb/lock_bypass.py:127-135`
**Blast radius:** `LockBypass.bypass` — 3 call sites (TUI callback, CLI `exploit usb lock-bypass`, auto-exploit).
**Test coverage:** NO — `tests/unit/test_usb_lock_bypass_paths.py:136` asserts only `metadata["dry_run"] is True`.

**Description:** the dry-run branch returns `success=True` with `access_level=AccessLevel.SHELL`. The same change set fixed exactly this in `wps.py:295` ("a simulation establishes no access: reporting NETWORK here would turn a dry run into a live-compromise claim"), and `AdbTcpConnector` already maps its simulation to `AccessLevel.NONE`. `LockBypass` is the remaining vector that reports a real access level for a simulation.

**Proof of concept / observed:**

```python
LockBypass(adb_path="adb").bypass("emulator-5554", method="backup", dry_run=True)
# success= True access_level= AccessLevel.SHELL metadata= {'dry_run': True}
```

**Recommendation:** return `AccessLevel.NONE` when `dry_run`, mirroring `WpsAttacker.to_exploit_result`; keep `success=True` only if the contract means "simulation completed", and make the result's `metadata["dry_run"]` the thing the UI branches on. Add the missing assertion to `test_dry_run_and_result_conversion`.

---

## 4. Needs validation

### D-5: a >64 MiB capture skips the raw-text HTTP shortcut — dismissed for decodable captures, real for undecodable ones

**File:** `dfs/modules/network/parser.py:40`, `:43-63`
**Claim:** above `_RAW_TEXT_SCAN_LIMIT_BYTES` the file is not read as text, so `texts` is empty and HTTP endpoints that exist only as printable strings in the capture are not discovered — while `status` stays `"ok"` because it is derived from `total_packets` (`:214-218`). The skip is logged at `info` only; nothing in the returned payload or in the enrichment run entry records that a shortcut was skipped.
**Blocker:** needs a valid capture >64 MiB (a real pcap/pcapng with text payload) to measure the endpoint delta. A synthetic non-pcap file cannot show it.
**Local plan:** generate a pcap with `scapy` whose payloads carry `GET /api/...` strings and pad it past 64 MiB; run `analyze_pcap` on it and on a truncated <64 MiB variant; compare `http.request_count` and `api_discovery` output. If they differ, record `text_scan: "skipped"` in the payload (the repo's failure-is-not-empty rule) or raise the cap with a streamed scan.

**Status (2026-10-21): dismissed by measurement — the premise does not hold.**
A real capture was built with `scapy` frames written as a valid libpcap file:
50 000 packets of `GET /api/v2/orders?...` / `GET /api/v2/users?...` with
`Host: api.oversize.test`, padded to **64.7 MiB** (67 875 024 bytes > the 64 MiB
limit), plus a 25.9 MiB variant of the same traffic. `analyze_pcap` on the
oversized capture logged `pcap_raw_text_scan_skipped` and still produced the
**same four endpoints** as the in-limit capture and as the same file with the
scan forced: `api.oversize.test/api/v2/{orders,users}?tenant=acme` and their
`https://` forms, `http.request_count=2`, `status=ok`, `hosts` unchanged. The
skip costs nothing because the payload texts reach `texts` from the native
packet reader, and from the streaming scapy fallback when the native reader
declines the file (it errors above `MAX_NATIVE_PACKETS = 250_000`).

Measured cost of the shortcut on the same 64.7 MiB file: **17.13 s and 258.9 MB
peak** with the scan forced, against **0.13 s and 0.1 MB** with it skipped. So
the cap is doing useful work and, for a capture the packet readers decode,
there is no endpoint delta. Pinned by
`tests/unit/test_capture_memory_limits.py::test_a_skipped_raw_text_scan_loses_no_http_endpoints`,
which builds a real pcap and asserts an identical endpoint set with the limit
forced down.

**Second measurement (2026-10-21): the premise does hold for a link type neither
reader decodes.** A libpcap file with `LINKTYPE_USER0` (147) carrying
`https://api.linktype.test/api/v2/orders?tenant=acme` payloads behaves
differently: the native reader supports only link types 0/1/12/14/101, so it
counts the 400 packets, parses none, and — because `native_success` is derived
from the packet count — the scapy fallback never runs. The raw-text scan is then
the only text source. Measured: **0.5 MiB → `texts=1`, 2 endpoints, `http=1`**;
**65.6 MiB → `texts=0`, 0 endpoints, `status="ok"`**. That is the silent gap the
finding described, and the recommendation above was applied to it: `analyze_pcap`
now returns `text_scan: "scanned" | "skipped"`, `summarize_pcap` and
`extract_api_endpoints_from_pcap` carry it, and the discovery's `review_notes`
says the raw text was not scanned when the scan was skipped and packet parsing
produced no text. No cap was raised and no streamed scan was added — the payload
now states what was and was not looked at.
Pinned by
`tests/unit/test_capture_memory_limits.py::test_a_skipped_scan_of_an_undecodable_link_type_says_so`.

---

## 5. Test coverage of the changed behaviour

| Changed behaviour | Test | Verdict |
|---|---|---|
| Event chain deleted row / edited row | `tests/unit/test_case_event_chain.py` | ✅ |
| Event chain **store missing / corrupt** | — | ❌ D-1, D-2 |
| Stored paths relative + re-rooted | `tests/unit/test_case_log_paths.py` (new) | ✅ |
| `JobLogTail` status/error | `tests/unit/test_case_log_paths.py` | ✅ |
| Auth log chain write/read | `tests/gui/test_auth_log.py` | ✅ |
| Auth log mixed legacy + tampered | — | ❌ D-3 |
| WPS dry run → `AccessLevel.NONE` | `tests/unit/test_wps_dry_run.py` (new) | ✅ |
| LockBypass dry run access level | `test_usb_lock_bypass_paths.py:136` | ❌ asserts metadata only |
| ADB exit status is failure | `tests/unit/test_usb_lock_bypass_paths.py` | ✅ |
| pcap single parse | `tests/unit/test_network_parser*.py` | ✅ |
| pcap text-scan skip | `tests/unit/test_capture_memory_limits.py` (new) | ✅ — no endpoint delta when a reader decodes the packets, and `text_scan: skipped` when neither does (D-5 measured both ways) |

---

## 6. Blast radius

| Function | Callers | Risk | Priority |
|---|---:|---|---|
| `case_integrity_report` | 6 | HIGH | P0 |
| `CaseStore.open` | 9 (all store users) | HIGH | P0 |
| `export_case_bundle` | 3 | HIGH | P0 (inherits D-1/D-2) |
| `read_auth_records` | 0 in-tree, 1 documented | MEDIUM | P1 |
| `LockBypass.bypass` | 3 | MEDIUM | P1 |
| `analyze_pcap` | 3 | MEDIUM | P2 |

---

## 7. Recommendations

### Immediate (blocking)
- [ ] D-1: read the event chain without creating/migrating the store; missing chain ≠ `verified`.
- [ ] D-2: corrupt/unreadable store returns `invalid`, never a traceback; bundle export still produces a report.
- [ ] Add tests: store file removed; store file corrupted; `verify_event_chain([])`.

### Before release
- [ ] D-3: verify hashed records that follow a legacy line; mixed file is not "legacy".
- [ ] D-4: `LockBypass` dry run → `AccessLevel.NONE`, plus the missing assertion.
- [x] D-5: measured on a real 64.7 MiB capture (no endpoint delta, 17 s / 259 MB saved) and on a `LINKTYPE_USER0` capture, where the skip is the only text source; the payload now records `text_scan` and the discovery says when the scan was skipped.

### Technical debt
- [ ] `_STORED_PATH_ROOTS` re-rooting is anchored on the literal `logs`/`derived` path component; a case directory that itself contains `logs` in its name will re-root to `<newcase>/logs/<oldcase>/…`. Harmless today (the path simply does not exist and reads as `empty`) but it makes "not found" indistinguishable from "wrongly re-rooted".
- [ ] `append_auth_record` re-reads the whole log to find the last hash on every append (O(n²) over a long case). A cached tail hash or an `entry_hash` sidecar would keep the chain cheap.

---

## 8. Methodology and limitations

**Strategy:** SURGICAL/FOCUSED hybrid — 1049-file repository; reviewed 100% of changed production files (22), the four security-relevant modules in full, and the surrounding functions each change calls or is called by (one hop).

**Techniques used:** full working-tree diff per area; `grep` for every removed symbol (`AsyncAdbClient`, `AdbOperationMixin`, the six removed `AdbClient` methods) to confirm no production caller; caller counting for blast radius; test-file mapping for each changed behaviour; four local reproductions (store deletion, store corruption, auth-log legacy bypass, dry-run access level); one schema read of the audit skill's findings format.

**Coverage limits, stated plainly:**
- Not reviewed: the 29 test-file diffs line by line (skimmed for coverage mapping), `dfs/templates/executive_report.html` (not in the diff), Rust (`dfs-core/` is unchanged in this diff; a separate `rust-review` is warranted for the crate), and the TUI rendering code.
- No concurrent-writer or filesystem-permission analysis was done on the case store; SQLite WAL behaviour under two processes is out of scope for this pass.
- D-5 was measured on two real-format captures: one decodable (no delta) and one
  `LINKTYPE_USER0` (delta, now recorded). Other unsupported link types and
  pcapng interface variants were not enumerated; the `text_scan` field covers
  them without needing a per-format test.
- Windows-only environment: no POSIX permission bits, no symlink behaviour tested.

**Confidence:** HIGH for D-1, D-2, D-4 (reproduced); HIGH for D-3 (reproduced, though no in-tree reader consumes the verdict); HIGH for D-5 (measured on two real over-limit captures, one per outcome).

---

## 9. Appendix — reproduction commands

```bash
# all four probes live in .scratch/audit-20261021/ (gitignored)
.venv/Scripts/python.exe .scratch/audit-20261021/probe_store.py     # D-1, D-2
.venv/Scripts/python.exe .scratch/audit-20261021/probe_authlog.py   # D-3
.venv/Scripts/python.exe -c "from dfs.modules.exploitation.usb.lock_bypass import LockBypass; \
  print(LockBypass(adb_path='adb').bypass('emulator-5554', method='backup', dry_run=True))"  # D-4
```

Machine-readable records: `.scratch/audit-20261021/findings.json`.
