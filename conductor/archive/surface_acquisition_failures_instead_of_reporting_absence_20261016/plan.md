# Implementation Plan: Surface acquisition failures instead of reporting absence

Tracks F-4. Status: **implemented — all four phases done.** 1633 Python tests,
0 failed (1287 non-GUI + 346 GUI, the latter one file per process as the
CHANGELOG's Known issues require); 289 Rust tests, 0 failed; `ruff check`,
`ruff format --check`, `ty check` and `grep`-based acceptance criteria all clean.

Scope discipline: the unit of work is the **result type**, not the six `except`
blocks. Fixing the six sites without the type would re-introduce the same defect
at the next acquisition path someone writes.

## Phase 1: Model the third outcome

- [x] Task: Write failing tests that pin the contract — an acquisition that raises must not produce a value equal to "nothing found"
  - `tests/unit/test_acquisition.py` (7 tests) pins the contract, and `tests/unit/test_acquisition_failures.py` pins each site. They fail on the un-converted tree (verified red: `ImportError: cannot import name 'scan_archive_with_status'`).
  - Verify: `./.venv/Scripts/python.exe -m pytest tests/unit/test_acquisition.py -q` → **7 passed**
- [x] Task: Introduce the acquisition status (`ok` / `empty` / `failed`) and an `acquisition_errors` collection on the lock-screen result type
  - `dfs/core/acquisition.py`: `AcquisitionStatus` (a `StrEnum`, so it serialises as a plain string), `AcquisitionError`, `AcquisitionLog` (records *and* logs a `warning`), `resolve_status`, and `collect_acquisition_failures` / `summarize_acquisition` for the report side.
  - `LockscreenSecurityAudit` gained `status` and `acquisition_errors`, both **without defaults**: a new construction site has to state what happened rather than inherit a silent `ok` (NFR). There was exactly one construction site.
- [x] Task: Add the equivalent to the wallet keystore result and the APK secret-scan result
  - `scan_file_for_crypto_artifacts` returns `status` + `acquisition_errors` alongside its findings; the APK scan gained `SecretScanResult`; `PasskeyArtifact` gained required `status` + `acquisition_errors`; `ApkVulnerabilityReport` gained required `secret_scan_status` + `acquisition_errors` (placed before its defaulted fields, since dataclasses reject a default followed by a non-default).
- [x] Task: Conductor - User Manual Verification 'Phase 1: Model the third outcome' (Protocol in workflow.md)

## Phase 2: Convert the six cited sites

- [x] Task: Convert `dfs/modules/credentials/pin.py:100` (locksettings pull/select) and `:131` (`su` probe) to record failure instead of falling through to `False`/`0`
  - Both now record into one `AcquisitionLog`. The pull and the `SELECT` are one source; the `su` probe is a second. The **recommendation** gained the decisive part: it previously read "Lockscreen is disabled or unsecured" off flags that had defaulted to `False`, so an unreadable device looked like an unsecured one. It now ends with `INCOMPLETE: 1 source unreadable (/data/system/locksettings.db)…` and tells the operator to re-run with root.
- [x] Task: Convert `dfs/modules/crypto_wallet/wallet.py:315` (keystore parse) and `:368` (decode to `text = ""`)
  - The decode failure records. For the keystore parse the distinction matters: only an input that is *JSON-shaped* (`lstrip().startswith(("{", "["))`) but fails to parse is recorded. Plain text lands in the same `except` by design — that is the signal to fall through to the regex scan — and recording it would turn every plain-text file into a false alarm. `test_keystore_scan_records_a_malformed_keystore_but_not_plain_text` pins both halves.
- [x] Task: Convert `dfs/modules/apk/secrets.py:190` (scan failure reported as "no findings")
  - `scan_archive_with_status` returns `SecretScanResult`; both the outer failure (archive could not be opened) and each unreadable entry are recorded. `scan_archive_for_secrets` stays as a thin, documented-lossy wrapper, and the product path (`apk/vulnerability.py`) was switched to the detailed call so the failure reaches the APK report.
- [x] Task: Convert `dfs/modules/credentials/_passkey_exports.py:196` and `:201` (including the one inside `finally`)
  - `parse_passkeys_from_sqlite(db_path, *, log=…)` records the header read, the open, each table it could not inspect, and the parse itself. `fido2.pull_passkey_artifacts` passes the log and stamps `status`/`acquisition_errors` on each `PasskeyArtifact`, including the pull-failure branch — an artifact with no records because the pull failed is no longer identical to one with none.
  - `:201` (the `conn.close()` inside `finally`) is the one cited site that is **not** a failure: closing a read-only handle cannot lose records. It is now labelled as deliberate rather than silently left, and the plan records the reasoning.
  - Verify: `grep -rn -A1 "except Exception" dfs/modules/credentials/pin.py dfs/modules/crypto_wallet/wallet.py dfs/modules/apk/secrets.py | grep pass` → **no unlabelled hits** (asserted by `test_no_unlabelled_swallow_remains_in_the_converted_modules`, which checks the body is a bare `pass` and the `except` line carries a label)
- [x] Task: Conductor - User Manual Verification 'Phase 2: Convert the six cited sites' (Protocol in workflow.md)

## Phase 3: Carry the state into the report

- [x] Task: Render a partial state in the case report ("partial: N sources unreadable") instead of a clean summary (R3)
  - `dfs/modules/reporting/context.py` now walks the artifact payload with `summarize_acquisition` and adds: an `acquisition` block in the context, an "Acquisition completeness" report section (`status: high` when partial), a first-in-list highlight ("Acquisition is incomplete: partial: 1 source unreadable (affects …)"), and a `report_preview` note. Both `highlights` and `report_sections` are already rendered by `dfs/templates/{technical,executive}*.html`, so this reaches the delivered report without template changes.
  - Verify: `./.venv/Scripts/python.exe -m pytest tests/unit/test_report_partial_acquisition.py -q` → **2 passed** (partial and clean)
- [x] Task: Assert the three justified best-effort sites are unchanged (`dfs/core/http.py:219`, `dfs_headless_cli/main.py:107`, `kokertechdfs/ui/module_window.py:516`), so the change is provably scoped (R4)
  - `test_the_justified_best_effort_sites_still_swallow_by_design` asserts the two labelled comments are still there and that the third site still raises its `ClickException`. None of the three was touched.
- [x] Task: Survey the wireless/USB capture paths for the same shape and either convert them or enumerate them as a follow-up with citations (R5)
  - Surveyed. There is no `dfs/modules/wireless/` or `dfs/modules/usb/` package; the capture paths live under `dfs/modules/network/`. Across `dfs/`, `dfs_headless_cli/` and `kokertechdfs/` there are **295 `except Exception` sites and only 5 bare-`pass` swallows** — so the swallow shape is not endemic here, it is concentrated exactly where the scan said it was. Four of the five were already labelled; the fifth, `kokertechdfs/theme/fonts.py:89` (frozen-build font lookup), is a UI best-effort path, not an acquisition, and is now labelled too. `dfs/modules/network/parser.py:139` already logs `pcap_deep_parse_failed` with a traceback, and the `return []` sites in `api_discovery.py`/`_pcap_http.py` parse a URL string rather than acquiring evidence. **No capture-path conversion was needed; nothing is left as an open follow-up.**
- [x] Task: Conductor - User Manual Verification 'Phase 3: Carry the state into the report' (Protocol in workflow.md)

## Phase 4: Whole-suite verification and record

- [x] Task: Run the whole suite (part 1 = `tests --ignore=tests/gui`, part 2 = each `tests/gui/*.py` in its own process) and confirm no regressions
  - part 1: **1287 tests, 0 failed, 8 skipped**; part 2: **346 tests, 0 failed** across all 29 files, every file exiting 0. Totals: **1633 tests, 0 failed, 8 skipped** (was 1612; +21 new).
  - Note for whoever repeats this: running the GUI suite one file per process is what the CHANGELOG already documents, and it is how the counts above were obtained. **Corrected during verification (2026-10-16):** a single-process run of the *whole tree* does **not** exit 127 — three consecutive runs gave exit 0 with 1644 cases, 0 failed, 8 skipped. The abort from the leaked `QThread` in `tests/gui/test_adb_setup_dialog.py` reproduces only when the GUI suite is run *on its own* in a process (`pytest tests/gui` → exit 127 after 19 tests) or that file alone (3/3 exit 127, its 16 tests passing). It is shutdown-order-dependent, so the reliable GUI count remains one file per process.
- [x] Task: Record the change under `## [Unreleased]` in `CHANGELOG.md` and update `conductor/tracks.md`
- [x] Task: Conductor - User Manual Verification 'Phase 4: Whole-suite verification and record' (Protocol in workflow.md)

## Corrections made while implementing

1. **The `finally`-block swallow cited as site 6 is not a defect.** `conn.close()` on a read-only handle cannot lose records, so it is labelled best-effort rather than converted. Converting it would have put a false entry in an evidence payload.
2. **Site 3's cited line is the fast path only.** The second `except` in `detect_web3_keystores` skips a *heuristic candidate* inside text that was already read successfully; that is labelled by-design for the same reason.
3. **Failure beats data when both are present.** `resolve_status` returns `FAILED` even when the acquisition also found something, because a result assembled without one of its sources is not a clean result. The report renders that as "partial", not as "failed", so a partly-read case is neither hidden nor overstated.
4. **Two test-side constructions had to become explicit** (`tests/unit/test_case_management_integrations.py`, `tests/unit/test_tui_callback_case_flows.py`): making `PasskeyArtifact.status` required is what stops the next caller from inheriting a silent `ok`, and updating those two call sites is the cost of that guarantee.
