# Project X-Ray scan — Dfs (KokertechDFS)

**Scanned:** 2026-10-20 · **Commit:** `9142dfe` on `main`, clean tree, no remote
**Previous scan:** `SCAN_REPORT_Dfs_20261016.md` (all eight of its tracks are archived and verified)
**Conductor status:** initialized — `conductor/` present, eight archived tracks, none active

## 0. How to read this report

The first scan found a project with no CI, four red tests and a 100 MiB archive in
the tree. Those are gone, so this scan looks one level down: at places where the
tool states something it did not verify. That is the product's own stated
correctness rule (`conductor/product.md`: *never claim a reading the tool did not
make*), so a violation of it is both a defect and a credibility risk.

Every finding names a `file:line`, the consequence, and a command that proves it.
Four are proved by execution in §10; the rest by reading the named lines. Nothing
that could not be evidenced is included, and §8.5 records what was dropped.

## 1. Executive summary

The engine, the GUI and the CI are in materially better shape than in October's
scan: 1,718 passing tests on the declared 3.12 floor, a coverage floor of 80% now
enforced, five fuzz targets with a committed 28-seed corpus, a package-lock CI
that installs `--locked`, and version control restored. The remaining risk is
uniform in shape and concentrated in *claims*:

1. **The chain-of-custody verdict cannot fail.** `case_integrity_report` reports
   `modified_count=1` and `custody_chain_status=verified` for the same tampered
   file (proved, §10.1) — a forensic report asserting an integrity check it never
   performed.
2. **Silent truncation still reads as a clean result.** An APK whose 501st entry
   holds an AWS key scans as `status=empty, matches=0` (proved, §10.2), and an
   unparseable capture returns a capture dict with no status field (proved, §10.3).
3. **Two UI actions claim an effect they do not have.** "Evidence Bookmarked to
   Case" writes nothing (`kokertechdfs/ui/result_view.py:352`), and the case-switch
   dialog offers **Save** and then discards regardless (`kokertechdfs/ui/main_window.py:925`).
4. **Three gates pass over zero inputs.** `check_footprint.py --check-artifacts`
   exits 0 on a path that does not exist (proved, §10.4); the Windows job never
   runs that check at all; `ty` never type-checks the shipped GUI.
5. **Exploitation results claim success without reading the command's exit.** A
   failed `adb backup` returns `success=True, access_level=SHELL`
   (`dfs/modules/exploitation/usb/lock_bypass.py:287`).

**The one thing:** make the integrity verdict derive from the inventory that
already measured drift — `custody_chain_status` must come from
`modified`/`missing` counts, not from re-verifying a chain built moments earlier.

## 2. Coverage ledger

| Tier | Definition | Files | Bytes | Treatment in this scan |
|---|---|---|---|---|
| 1 | authored source (pico-profiled) | 707 | 5.2 MB | mechanical profile for all; **semantic read delegated by module** |
| 2 | docs, config, tests, generated text | 94 | 2.1 MB | read where they carry a claim (CI, pyproject, conductor docs, guards) |
| 3 | binary, vendored, oversized | 130 | 163.0 MB | inventory only — no `.pdb`/`.pyd`/`.exe` read |
| — | **walked** | **931** | **170.4 MB** | 7,710,557 characters profiled |

Semantic coverage was split into six module slices, each read against its own
tests: `dfs/core` + `dfs/modules/reporting`; the analysis modules
(`credentials`, `crypto_wallet`, `apk`, `runtime`, `exploitation`); CLI + TUI;
`kokertechdfs`; `dfs-core` Rust; `tests` + `scripts` + CI. This is a delegated
read, not a claim that one reader held 5.2 MB in view. Files read in full by the
coordinator for verification: `dfs/core/_case_jobs.py`,
`dfs/modules/reporting/chain_of_custody.py` (sections), `dfs/core/custody.py`,
`kokertechdfs/auth_log.py`, `pyproject.toml`, both workflows, `scripts/check_footprint.py`,
plus the exact windows cited below.

**Bulk directories not content-scanned** — all confirmed machine output:
`target` (14.0 GB), `dfs-core/fuzz/target` (1.2 GB), `.venv` and
`.venv-312/Lib/site-packages`, `build`, every `__pycache__`, `.git`, `.swarm`.
`.scratch/` (5 files) is local scratch and `.agents/` is tooling — neither is
product code; the sweep's "213 untested source files" and most marker/punctuation
hits come from those two trees and are excluded below.

**Git state:** clean at `9142dfe`; history starts 2026-10-20 (four commits), no
remote. Findings therefore describe committed code, not work in progress.

**Credential shapes:** 15 sites matched by shape; on inspection all are test
fixtures (`tests/unit/test_apk_secrets.py:23` — `AKIAIOSFODNN7EXAMPLE` and friends),
detection patterns (`dfs/modules/apk/_code_signals.py:97` — IV heuristics) or
sample BLE UUIDs. No live secret found; no value is reproduced here.

## 3. Macro scan

**Shape.** 575 Python files (4.2 MB), 116 Rust (866 KB), 35 markdown, 6 PowerShell.
Mass sits in `dfs/` (241 files) and `tests/` (217). One engine, five surfaces, as
`conductor/product.md` describes.

**Build.** `maturin` builds `dfs.dfs_core` from `dfs-core/`; `PyInstaller` specs in
`packaging/` produce the frozen Windows tree. Version `1.1.0` agrees across all
four manifests (verified). `uv.lock` pins 143 packages and CI now syncs with
`--locked`.

**Tests and CI.** 1,718 passed / 1 skipped on Python 3.12; whole suite exit 0 on
3.14. `.github/workflows/ci.yml` has four jobs (python 3.12/3.13/3.14, rust,
windows 3.13, packaging), `fuzz.yml` is scheduled and manual only. Coverage floor
`--cov-fail-under=80` at a measured 82%.

**Documentation.** `README.md` (26 KB), `docs/USER_MANUAL.md`,
`docs/MODULES_REFERENCE.md` (generated, guarded), `CHANGELOG.md` with `[Unreleased]`.
Conductor product/workflow/tech-stack docs match the tree.

**What is conspicuously absent.** No packaging job runs the PyInstaller specs
(§4 F-14); no installer or upgrade path; no remote, so no CI run has ever
executed; the TUI/CLI parity guard checks handlers exist, not that two actions
with the same name produce the same artifact.

## 4. Micro scan — per-area findings

Scores are impact / effort / risk / confidence, each 1–5. `÷` is
impact ÷ (effort × risk).

| ID | Tag | Where | Defect | I | E | R | C | ÷ |
|---|---|---|---|---|---|---|---|---|
| F-1 | `[improved]` | `dfs/modules/reporting/chain_of_custody.py:66` | custody verdict re-verifies its own freshly built chain, so drift cannot fail it | 5 | 3 | 2 | 5 | 0.83 |
| F-2 | `[improved]` | `dfs/modules/reporting/html_report.py:1906` | report content hash covers artifacts + inventory only, not conclusions | 3 | 2 | 2 | 4 | 0.75 |
| F-3 | `[improved]` | `dfs/core/custody.py:47` | four `_sha256_file` helpers, two signatures, one returns `"unreadable"` as a digest | 3 | 2 | 2 | 5 | 0.75 |
| F-4 | `[improved]` | `dfs/core/_case_jobs.py:107` | `job.logs_path` read unconfined → arbitrary file disclosure into job details | 4 | 1 | 1 | 4 | 4.00 |
| F-5 | `[improved]` | `dfs/modules/apk/secrets.py:214` | scan stops at 500 entries, reports `empty` with no acquisition note | 4 | 2 | 1 | 4 | 2.00 |
| F-6 | `[improved]` | `dfs/modules/network/parser.py:160` | unparseable capture returns a capture dict with no status field | 4 | 2 | 2 | 5 | 1.00 |
| F-7 | `[improved]` | `dfs/modules/exploitation/usb/lock_bypass.py:287` | `adb backup` result discarded; returns `success=True`, `SHELL` | 4 | 2 | 2 | 5 | 1.00 |
| F-8 | `[improved]` | `dfs/modules/exploitation/wifi/wps.py:75` | `dry_run` returns `success=True` with `pin="12345678"` | 3 | 1 | 1 | 5 | 3.00 |
| F-9 | `[improved]` | `dfs_headless_cli/actions/registry.py:444` | exploit capability inferred from id substrings, defaults to `implemented-live` | 3 | 2 | 2 | 5 | 0.75 |
| F-10 | `[UI/GUI/UX/GUX]` | `kokertechdfs/ui/result_view.py:352` | "Evidence Bookmarked to Case" writes nothing | 4 | 2 | 1 | 5 | 2.00 |
| F-11 | `[UI/GUI/UX/GUX]` | `kokertechdfs/ui/main_window.py:925` | Save/Discard dialog discards on every answer but Cancel | 3 | 2 | 1 | 5 | 1.50 |
| F-12 | `[UI/GUI/UX/GUX]` | `kokertechdfs/ui/result_view.py:207` | empty-but-successful result renders "Run an action to see results here." | 2 | 1 | 1 | 5 | 2.00 |
| F-13 | `[improved]` | `scripts/check_footprint.py:253` | `--check-artifacts` exits 0 over zero inputs | 4 | 1 | 1 | 5 | 4.00 |
| F-14 | `[improved]` | `.github/workflows/ci.yml:204` | Windows job builds the wheel and never inspects it; no job runs the PyInstaller specs | 4 | 2 | 1 | 4 | 2.00 |
| F-15 | `[improved]` | `pyproject.toml:88` | coverage omits `interactive.py`; `ty` (`:102`) skips `kokertechdfs` | 3 | 2 | 1 | 5 | 1.50 |
| F-16 | `[improved]` | `dfs_headless_cli/_tui_callback_case.py:343` | TUI custody writes JSON into `.txt` and never registers the artifact | 3 | 2 | 2 | 5 | 0.75 |
| F-17 | `[improved]` | `kokertechdfs/auth_log.py:104` | auth log lives outside the case and reads back as fewer records after tampering | 3 | 2 | 1 | 4 | 1.50 |

### F-1 — the integrity verdict is circular

`build_chain_of_custody_payload` hashes each entry as it builds it and then calls
`verify_chain_of_custody(entries)` on the list it just produced
(`dfs/modules/reporting/chain_of_custody.py:66`). `case_integrity_report` derives
`custody_chain_status` from that verdict (`dfs/core/_case_reporting.py:259`) while
separately counting `modified` artifacts from the inventory (`:244`). The two are
never compared.

**Proved:** a case with one artifact, whose bytes are then replaced, reports
`modified=1 custody=verified` (§10.1). A forensic report therefore prints
*Chain of custody: verified* on the same page as a modified artifact.

**Fix:** derive the verdict from the inventory statuses (`modified`/`missing` ⇒
`invalid`/`unverified`) and keep the chain's internal verdict as a separate
field. The hashing that would catch drift already exists in
`case_evidence_inventory` (`dfs/core/_case_reporting.py:147`).
**Verify:** §10.1 must print `modified=1 custody=invalid`.

### F-2 — the report hash does not cover what the report argues

`_report_version_stamp` hashes `case_id`, `artifacts`, `evidence_inventory` and
`integrity.summary` only (`dfs/modules/reporting/html_report.py:1920`). Sections,
timeline, job outcomes and recommendations are outside the digest while the
docstring promises a fingerprint over "the report's evidence-bearing data".

**Consequence:** conclusions can be edited and the published hash still matches.
**Verify:** build two contexts differing only in `sections` and compare
`_report_version_stamp(ctx)["report_content_hash"]` — identical.
**Fix:** include the rendered analysis payload, or narrow the claim and its label.

### F-3 — four hash helpers, one of which returns a word as a digest

`_sha256_file` exists at `dfs/core/custody.py:47`, `dfs/core/_case_common.py:24`,
`dfs/modules/reporting/chain_of_custody.py:79` and
`dfs/modules/runtime/booster.py:274`; two return `(digest, size)`, two return a
string, and `custody.py:55` returns the literal `"unreadable"` on `OSError` — a
value that string-compares equal for any two unreadable files.

**Consequence:** any fix to F-1 has no single answer to "what is a hash here", and
two unreadable artifacts can compare identical.
**Fix:** one helper in `dfs/core`, raising on unreadable input, four call sites.
**Verify:** `grep -rn "def _sha256_file" dfs/` returns one path.

### F-4 — `job.logs_path` is a file-read primitive

`_job_logs_tail` does `pathlib.Path(job.logs_path)` and reads it
(`dfs/core/_case_jobs.py:107`), and the value comes from the case manifest, which
a bundle exchanged between examiners supplies. No confinement to `case_dir`, no
`path_safety` check.

**Consequence:** a hostile or corrupted bundle makes the operator's job view
display an arbitrary file (e.g. a private key) as log lines.
**Fix:** resolve against `case_dir` and reject absolute/`..` paths with
`dfs.core.path_safety`.
**Verify:** point `logs_path` at a file outside the case and read
`case_job_details` — it must raise or return no tail.

### F-5 — a truncated secret scan reports "nothing found"

`scan_archive_with_status` stops at `if count > max_files` (`dfs/modules/apk/secrets.py:214`,
default 500 at `:192`) with no acquisition record, then publishes
`status=acquisitions.status(found=bool(matches))` (`:242`), which for zero matches
is `empty`.

**Proved:** an APK with 500 innocuous entries and a 501st containing an AWS key
scans as `status=empty matches=0 errors=0` (§10.2).
**Fix:** record the truncation through the `AcquisitionLog` already in scope, so
the status is `failed`/`partial` rather than `empty`.
**Verify:** §10.2 must not print `empty`.

### F-6 — an unparseable capture is a capture

`analyze_pcap` returns `{"total_packets": None, "protocols": {}, ...}`
(`dfs/modules/network/parser.py:160`) with no status key; both failure routes are
logging-only (`:49`, `:103` print rich tracebacks and fall through).

**Proved:** `analyze_pcap` on `b"not a capture"` returns keys
`['connections','dns','hosts','http','pcap','protocols','texts','tls','top_ports','total_packets']`
(§10.3) — no `status`, no `error`.
**Consequence:** the archived F-4 track's claim that acquisition failures are now
distinguishable does not reach the network path; a report can show a network
section for a capture that was never decoded.
**Fix:** return the `ok`/`empty`/`failed` triple with the parse error.

### F-7 — a failed lock bypass reports shell access

`_backup_bypass` runs `adb backup` and discards the `CompletedProcess`, returning
`success=True, access_level=AccessLevel.SHELL`
(`dfs/modules/exploitation/usb/lock_bypass.py:287`). No `returncode`, no stdout,
no timeout result is inspected. `_screenshot_bypass` and `_ui_automation_bypass`
share the shape.

**Consequence:** a declined on-device confirmation, `adb: device offline`, or a
rejected `settings put` is indistinguishable from a successful bypass, and the
claim reaches the case output.
**Fix:** read `returncode`/stderr and map failure to `success=False` with a
reason; the suite must be changed first — `tests/unit/test_usb_lock_bypass_paths.py`
currently pins the false success.

### F-8 — a dry run is reported as an attack

`attack(..., dry_run=True)` returns `success=True` with a fabricated
`pin="12345678"`, `password="testpassword"`
(`dfs/modules/exploitation/wifi/wps.py:75`), and `to_exploit_result` maps that to
`AccessLevel.NETWORK`.

**Consequence:** any caller that ignores `metadata.dry_run` (the CLI does) shows a
simulated PIN as recovered. The result metadata does carry `dry_run=True`; the
audit record type does not, so a trail cannot distinguish the two afterwards.

### F-9 — exploit maturity is inferred from the action's name

`registry.py:444` starts every uncatalogued `exploit.*` at `implemented-live`,
demotes on the substrings `.zeroclick`, `.chain.`, `.run.`, then overwrites with
`dependency-gated` for `exploit.scan.*` — so `exploit.scan.zeroclick` loses its
`poc-only` class.

**Consequence:** a new action named `exploit.run_shell` renders as live-capable in
the TUI and GUI badges with no catalogue row behind it.
**Fix:** require a catalogue row, or default to a conservative status.

### F-10 — the bookmark button bookmarks nothing

`_flag_current_evidence` emits `evidenceFlagged` and immediately paints
"⭐ Evidence Bookmarked to Case" (`kokertechdfs/ui/result_view.py:352`). The only
handler (`kokertechdfs/ui/main_window.py:792`) ignores its argument and sets a
3-second status message. Nothing is written to the case, manifest or store.

**Consequence:** the operator is told twice that a finding was filed; the case
contains no bookmark. This is the product's central rule broken by its primary
surface.
**Fix:** persist a bookmark artifact (or a manifest note) and report its id; on
failure say so.

### F-11 — Save and Discard do the same thing

`_open_case_browser` shows `Save | Discard | Cancel` with "Unsaved results may be
lost" (`kokertechdfs/ui/main_window.py:918`), then closes every module window for
any answer except Cancel, with the comment "save or discard — they close either
way" (`:925`).

**Consequence:** the operator who chooses the careful option loses the results
exactly as if they had discarded them.
**Fix:** implement the save branch, or remove the button and say what will happen.

### F-12 — an empty result looks like no result

`result_view.py:207` sets the placeholder "Run an action to see results here."
for a `data is None` result, while the banner already says "Completed". A
successful action that found nothing is therefore displayed as one that never ran.

**Verify:** `ResultView().show_result({"ok": True})` under `QT_QPA_PLATFORM=offscreen`
shows the placeholder.

### F-13 — the artifact gate passes over zero artifacts

`artifact_violations` skips any path that does not exist
(`scripts/check_footprint.py:253`); the CLI then prints
`Artifacts inspected: [...]` and succeeds.

**Proved:** on a nonexistent path and on an empty directory, `--check-artifacts`
exits **0** (§10.4).
**Consequence:** rename or empty `dist/` and the gate that exists to catch a
390 MB symbol file in a wheel reports success.
**Fix:** the invocation must require ≥1 artifact (leave `artifact_violations`'s
empty-list contract alone; the defect is at the call site).

### F-14 — the shipping platform never inspects or builds its own artifact

The Windows job builds an sdist/wheel (`ci.yml:201`) and runs the source
footprint check (`:204`); `--check-artifacts` exists only in the ubuntu packaging
job (`:271`), where a Windows `.pdb` cannot appear. No job runs
`packaging/*.spec` at all — `pyinstaller` appears in that workflow only inside
comments.

**Consequence:** a `.pdb` inside a Windows wheel, or a spec regression that drops
`docs/` or a Qt plugin, reaches the examiner; CI stays green.
**Fix:** run `--check-artifacts` on the Windows job, and build one spec with an
assertion that the entry executable exists.

### F-15 — two gates are scoped narrower than the shipped product

Coverage omits `dfs_headless_cli/interactive.py` (`pyproject.toml:88`, 368 lines
that wire wallet/credential/extraction actions), and `ty` checks only `dfs` and
`dfs_headless_cli` (`:102`) — never `kokertechdfs`, the primary shipping surface.

**Consequence:** the 80% floor and the type gate both skip code a user runs.
**Verify:** `pytest --cov=dfs_headless_cli --cov-report=term-missing tests/unit/test_cli_interactive.py`
and `ty check kokertechdfs`.

### F-16 — the TUI's custody action files an unregistered JSON blob

`case.chain_of_custody` writes `json.dumps(payload, indent=2)` into a `.txt` for
`format=txt|md` (`dfs_headless_cli/_tui_callback_case.py:343`) and returns without
registering the output, unlike `report.chain_of_custody`, which writes a real
document and registers it.

**Consequence:** the artifact exists on disk but not in the manifest, so the
bundle, lineage graph and integrity report omit a custody report the operator
believes they filed.

### F-17 — the authorization trail is outside the case and not tamper-evident

`kokertechdfs/auth_log.py` writes JSONL to `~/Documents/KokertechDFS/auth-log.jsonl`
(`:44`), and `read_auth_records` swallows `JSONDecodeError`/`OSError` (`:104`), so
a truncated or edited file reads back as fewer records — indistinguishable from
"no high-risk action".

**Consequence:** the proof that an operator authorised a live exploit cannot be
handed over with the case and can be altered without detection.

## 5. Pico scan — characters, symbols, numbers

| Signal | Count | Assessment |
|---|---|---|
| invisible chars / bidi | 0 | clean |
| homoglyphs | 1 | `scan-taxonomy.md` in the audit skill, prose — not product code |
| smart quotes / NBSP / dashes | 184 files | 32 `.md`, 17 `.rs`, 5 `.py` — prose and comments; no compared string affected that I could find |
| mixed EOL in one file | 0 | clean |
| CRLF-only | 37 | `AGENTS.md` + `conductor/` docs; `.gitattributes` stores LF, so this is checkout-side only |
| no final newline | 14 | 3 HTML templates, 4 runtime `.js`, 4 `.ps1`, 2 `pyproject.toml`, 2 docs — cosmetic, except the PowerShell files |
| empty files | 1 | `tests/__init__.py` — intentional package marker |
| long lines > 200 chars | 37 | concentrated in generated files (`action_field_specs.py`, templates) |

**Symbol-level.** The four `_sha256_file` copies (F-3) are the clearest
duplication; `dfs/modules/credentials/pin.py:259` holds a `try: pass / except`
whose handler cannot run; the exploit capability table (F-9) encodes control flow
as substrings of an identifier.

**Numbers.** `max_files=500` (F-5) is a silent cap; the pcap parser caps at
250,000 packets (`dfs-core/src/pcap.rs:10`) and *fails loudly* at the cap, which
is the pattern F-5 should copy; `adb` calls carry explicit timeouts (300 s on the
backup path) but their result is not read (F-7).

## 6. Pass A — comprehensive critique

Grouped by the four tags, with the counts that show what each pass produced:

- **`[improved]` — 14 findings.** All share one root: a value is computed and then
  never compared against the independent measurement beside it (F-1 against the
  inventory, F-7 against the exit code, F-5 against the truncation counter, F-13
  against the artifact count).
- **`[upgraded]` — 0 findings.** Nothing here needs a rewrite; every fix is
  plumbing between two things the codebase already computes.
- **`[new feature]` — 0 findings.** The domain surface is broad (five operator
  surfaces, 119 actions); no capability gap was found that outranks a correctness
  defect.
- **`[UI/GUI/UX/GUX]` — 3 findings.** F-10, F-11, F-12, all in `main_window.py` or
  `result_view.py`, all "the interface says something the system did not do".

**Self-check.** F-12 is the weakest of the seventeen: it is a wording defect with
a visible contradicting banner. It is kept because the product defines
`empty` ≠ `not run` as non-negotiable, and dropped no lower than last place.

## 7. Pass B — persona critiques

Five personas, run independently, each required to add something Pass A did not
have and to disagree with one of its findings.

**Principal maintainer.** *Unique:* `_sha256_file` exists four times with two
signatures and two error contracts (`dfs/core/custody.py:47` returns the string
`"unreadable"` as a digest), so F-1's fix has no single definition of a hash to
build on. *Disagreement:* F-7's impact is 5 in Pass A's draft — too high; the
bypass is opt-in, lab-gated and confirmed per action, and the false claim lands in
the operator's own audit record, not a report. Impact 3. *Ignorance:* whether
hashing every artifact is affordable on multi-GB evidence — F-1's fix makes it
more frequent.

**Security & privacy auditor.** *Unique:* the auth log (`kokertechdfs/auth_log.py:44`)
sits outside the case directory, is unhashed, and its reader swallows decode
errors (`:104`), so the machine-readable proof of authorisation can be edited and
cannot travel with the bundle. *Disagreement:* F-8's framing is wrong — deleting
the dry run would remove a useful simulation; the defect is that the audit record
has no `dry_run` field. *Ignorance:* whether `adb backup` exits non-zero when the
user declines, and what a court accepts as audit evidence.

**Domain operator.** *Unique:* the report's content hash (`html_report.py:1906`)
covers artifacts and inventory but not conclusions, so an examiner who quotes it
in cross-examination is quoting a fingerprint that does not cover what they
argued. *Disagreement:* F-12 is over-rated — the green "Completed" banner is
already on screen; F-1, F-5 and F-8 put false statements into deliverables and
should be fixed first. *Ignorance:* whether 500-entry truncation bites real APKs;
performance at 10× case size.

**Interface designer.** *Unique:* the case-switch dialog offers **Save** and then
discards (`kokertechdfs/ui/main_window.py:918`, `:925`) — the one place the
interface lies about the exact thing the user asked to avoid. *Disagreement:* F-9
is misfiled as a UI defect; the badge renders faithfully what the registry
manufactures. *Ignorance:* contrast, screen-reader behaviour and focus order
without a display or AT-SPI.

**Release / infrastructure engineer.** *Unique:* nothing in CI builds the frozen
Windows bundle — `pyinstaller` appears in `ci.yml` only in comments, so a spec
regression ships in the first green build. *Disagreement:* F-13 is misfiled as a
library bug; `artifact_violations([]) == []` is a defensible contract, and the
defect is that the caller treats "inspected 0" as a pass. *Ignorance:* whether
either spec still builds, and upgrade/rollback, which has no installer and no
remote.

## 8. Pass C — synthesis

### 8.1 Deduplication

- F-1, F-2 and F-3 collapse into one root: *integrity data exists but is not what
  the verdict is computed from*. F-1 is the report-facing defect; F-3 is the
  obstacle to fixing it; F-2 is the same mistake one layer up.
- F-5 and F-6 collapse into one class: *a bounded or failed acquisition publishes
  `empty`*. F-5 is proved, F-6 is proved; both need the same `ok/empty/failed`
  treatment the F-4 track applied elsewhere.
- F-13 and F-14 are one class: *a gate whose scope is empty passes*. F-13 is the
  script, F-14 is the job that never calls it, F-15 is the two gates with a
  narrower scope than the product.

### 8.2 Contradictions and resolutions

| Contradiction | Resolution |
|---|---|
| Pass A rates F-7 impact 5; maintainer says 3 | **4.** It is a false claim in a case record (not a report), opt-in and confirmed, but it is the strongest false-success path in the codebase. |
| Persona wants the WPS dry run deleted; Pass A wants it fixed | **Keep the simulation, fix the record.** Deleting a documented feature to fix a status bug is a scope inversion; `OperationRecord` gains `dry_run`, and `to_exploit_result` maps a dry run to a distinct access level. |
| F-12 called a UI lie; operator says over-rated | **Keep, rank last.** It contradicts `conductor/product.md`'s `empty` ≠ `not run` rule, but it harms nobody's conclusions. |
| F-9 filed `[UI/GUI/UX/GUX]`; designer says registry bug | **`[improved]` at the registry.** The badge is honest; the derivation is not. |
| F-13 filed as a script bug; release engineer says call-site | **Call-site fix.** `artifact_violations`'s empty contract stays; CI must assert it inspected ≥1 artifact. |

### 8.3 Blind spots the passes nearly missed

- **Marker debt is not in product code.** All 8 `BUG`, 4 `FIXME`, 4 `HACK`, 3 `XXX`
  markers live in docs, the audit skill or `.scratch/` — none in `dfs/`,
  `dfs-core/src/` or `kokertechdfs/`. That is a genuine sign of health and is
  reported because its absence is otherwise invisible.
- **The test-gap list is mostly noise.** Of 213 "untested" Tier-1 files, the
  product-code ones cluster in the GUI's `main_window.py` handlers
  (`_on_evidence_flagged`, `_open_case_browser`, `_handle_device_quick_action`),
  which is exactly where F-10 and F-11 live.
- **Coverage measures Linux, the product ships Windows** (F-14/F-15): the number
  is real, its scope is not the shipped artifact.

### 8.4 Ranked best options

Ranked by impact ÷ (effort × risk); confidence breaks ties. Tracks group findings
by coherence, not by tag.

| # | Track | Type | Findings | I | E | R | ÷ | Phases |
|---|---|---|---|---|---|---|---|---|
| 1 | Gates that measure nothing | `refactor` | F-13, F-14, F-15 | 4 | 2 | 1 | 2.00 | 2 |
| 2 | Case-bundle hardening | `bugfix` | F-4, F-17 | 4 | 2 | 1 | 2.00 | 2 |
| 3 | Evidence integrity the report can defend | `bugfix` | F-1, F-2, F-3 | 5 | 3 | 2 | 0.83 | 3 |
| 4 | Truncation and failure must not read as empty | `bugfix` | F-5, F-6 | 4 | 3 | 2 | 0.67 | 3 |
| 5 | Exploitation claims that match what happened | `bugfix` | F-7, F-8, F-9 | 4 | 3 | 2 | 0.67 | 3 |
| 6 | The interface stops claiming | `bugfix` | F-10, F-11, F-12 | 4 | 3 | 1 | 1.33 | 3 |
| 7 | Surface parity for custody artifacts | `bugfix` | F-16 | 3 | 2 | 2 | 0.75 | 1 |

**Execution order** (dependencies override the score): **1 → 3 → 4 → 5 → 2 → 6 → 7.**
Gates first (cheap, and they guard every later change); integrity before any
report work, because a report built on a circular verdict encodes the defect;
status-truthfulness before exploit claims, since the exploit paths reuse the same
result types; case-bundle hardening before the UI work, because the bundle is what
the UI exports; parity last, as it is one handler.

### 8.5 Rejected options

- **Deleting the WPS dry-run path.** Rejected — it removes a documented feature to
  fix a status bug (§8.2).
- **Rewriting `load_case_manifest` into SQL projections.** Real (every single-id
  lookup materialises the case), but unmeasured; it needs a benchmark before it can
  be ranked, and nothing here is slow enough to justify guessing.
- **Enabling `ty check kokertechdfs` in this scan.** Folded into F-15 as a gate-scope
  fix; whether the GUI type-checks cleanly is unknown and would need its own change.
- **Adding a Windows PyInstaller job as a new CI file.** Rejected in favour of
  extending the existing `windows` job (F-14), to keep one workflow per concern.
- **Purging the 184 smart-quote hits.** Mostly markdown and comments; a bulk edit
  would create a large, low-value diff.

### 8.6 The one thing

**Compute `custody_chain_status` from the inventory's `modified`/`missing` counts
instead of re-verifying a chain the same function just built** — a forensic tool
whose integrity verdict cannot fail is asserting the one thing it exists to prove.

## 9. Conductor handoff

Conductor is **initialized**. The seven tracks above are ready to scaffold; this
report does not create them, because an unrequested track pollutes
`conductor/tracks.md`.

| # | Track name | Type | Goal | Scope | Acceptance | Phases |
|---|---|---|---|---|---|---|
| 1 | Gates that measure nothing | refactor | Every gate inspects ≥1 real input and covers the shipped package | F-13, F-14, F-15 | `--check-artifacts dist` fails on an absent path; Windows job runs it; coverage + ty include the shipped surfaces | 2 |
| 2 | Case-bundle hardening | bugfix | A received bundle cannot read outside its case or silently lose audit records | F-4, F-17 | `job.logs_path` outside `case_dir` returns no tail; auth log chains and travels with the case | 2 |
| 3 | Evidence integrity the report can defend | bugfix | Tampering makes the custody verdict fail | F-1, F-2, F-3 | `modified=1 ⇒ custody=invalid`; one `_sha256_file`; hash covers conclusions or the claim is narrowed | 3 |
| 4 | Truncation and failure must not read as empty | bugfix | Bounded or failed acquisition publishes `failed`/`partial`, never `empty` | F-5, F-6 | 501st-entry APK is not `empty`; unparseable pcap carries a status | 2 |
| 5 | Exploitation claims that match what happened | bugfix | Success requires evidence; simulations are labelled | F-7, F-8, F-9 | A failing `adb`/`reaver` call yields `success=False`; dry run is distinguishable in the audit record; uncatalogued actions are not `implemented-live` | 3 |
| 6 | The interface stops claiming | bugfix | Every GUI action that reports an effect performs it | F-10, F-11, F-12 | Bookmark creates a case record; Save saves or is removed; empty-but-successful shows a completed-empty state | 3 |
| 7 | Surface parity for custody artifacts | bugfix | Two custody actions produce one kind of artifact | F-16 | TUI `case.chain_of_custody` registers what it writes | 1 |

## 10. Verification appendix

Run from the repository root with `./.venv/Scripts/python.exe`; all four were
executed for this report.

**10.1** Chain of custody versus a tampered artifact

```python
from dfs.core._case_common import create_case_workspace
from dfs.core._case_artifacts import register_case_artifact
from dfs.core._case_reporting import case_integrity_report

d = pathlib.Path(tempfile.mkdtemp()) / "case"
create_case_workspace(case_dir=d, case_id="C-1", examiner="ex", title="t")
f = d / "evidence" / "dump.bin"
f.write_bytes(b"original evidence bytes")
register_case_artifact(case_dir=d, path=f, category="evidence", source_command="pull")
f.write_bytes(b"tampered evidence bytes")
s = case_integrity_report(d)["summary"]
print(s["modified_count"], s["custody_chain_status"])
```

Observed: `1 verified`.

**10.2** APK secret past the cap

```python
# 500 x assets/fN.txt = "hello world", then assets/zzz_last.txt = "key=AKIAIOSFODNN7EXAMPLE"
from dfs.modules.apk.secrets import scan_archive_with_status

r = scan_archive_with_status(apk)
print(r.status.value, len(r.matches), len(r.acquisition_errors))
```

Observed: `empty 0 0`.

**10.3** Unparseable capture

```python
from dfs.modules.network.parser import analyze_pcap

print(sorted(analyze_pcap(p)))  # p contains b"not a capture"
```

Observed: `['connections','dns','hosts','http','pcap','protocols','texts','tls','top_ports','total_packets']` — no status field.

**10.4** Artifact gate over zero inputs

```bash
python scripts/check_footprint.py --check --check-artifacts /tmp/does-not-exist; echo $?
```

Observed: `Artifacts inspected: ['/tmp/does-not-exist']`, `No local-only content
inside the inspected artifacts.`, exit `0`. Same for an empty directory.

**Sweep artifacts:** `_xray_scan/digest.md`, `_xray_scan/files.tsv`,
`_xray_scan/inventory.json` (gitignored; re-derivable with
`.agents/skills/project-xray-deep-scan-triscale-audit/scripts/xray_sweep.py`).

**Limitations of this scan.** The semantic read was delegated across six module
slices, not performed by one reader over 5.2 MB; Tier 3 binaries were not read;
the GUI was not rendered (no display), so contrast, focus order and screen-reader
behaviour are unjudged; no fuzz target has ever run under a sanitizer on this host
(WSL/Docker blocked), so parser robustness is evidenced by replay only; and with
no remote, no CI job has executed.
