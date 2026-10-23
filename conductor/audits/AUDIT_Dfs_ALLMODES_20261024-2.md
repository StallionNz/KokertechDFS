# Audit: Dfs — all modes — 2026-10-24

This file holds the five modes whose artifact is normally inline — `diff`, `spec`,
`perf`, `ui` and `release`. `repo` and `security` were written separately:

- `AUDIT_Dfs_REPO_20261024-2.md` — 6 findings, 3 medium, 3 low.
- `AUDIT_Dfs_SECURITY_20261024-2.md` — 2 findings, 1 needs-validation.
- this file — the change under review, and the gates around it.

Findings are cross-referenced by fingerprint rather than repeated in full.

**Source ref:** `3a7bad2` on `main`; worktree clean except eight untracked audit reports
and the `_audit2/` scratch log directory.
**Load assumed:** one examiner, one case, local desktop tool.

---

## Mode: `diff`

**What the change does.** Two commits implement the 2026-10-24 audit: the fuzz corpus is
pinned to fixed link-layer addresses and regenerated; the keystore, case-integrity and
authorization-record paths now carry an explicit failed outcome instead of an empty one;
the handshake check distinguishes "not found" from "could not check" and verifies the
file airodump-ng actually wrote; tar extraction and AB headers are bounded and parsed;
`--version` no longer imports the command tree; the auth log appends in constant time and
is created 0600; a bundle export cannot silently widen when the manifest is unreadable;
and the archive-scan ceiling has one source. The second commit also surfaces the keystore
status and key entries in the CLI artifact, quotes the two extraction helpers' table
names, and re-exports `HandshakeCheck`.

**Scope:** `git diff 1245cfd..HEAD` — 83 files, +3,278 / −491 across the two commits.

### Findings introduced by this change

- **[P3] A device with no Keystore 2.0 database is reported as a failed read** —
  `dfs/modules/credentials/keystore.py:74`, status at `:96`. New: the acquisition log
  records every pull exception, including adb's "No such file or directory". Reproduced;
  details in the repo report, fingerprint `e83a5b47`.
- **[P3] `--help` still imports every command group** — `dfs_headless_cli/main.py:60`.
  The lazy registration stopped at `--version` (353 ms, no ADB import); `--help`
  resolves each name through `get_command` and pays 1.7–2.0 s. Fingerprint `7c1de9a0`.

**Pre-existing (not introduced here).** Real, and in the repo report:

| Fingerprint | Finding | Why it is not this change's |
|---|---|---|
| `4a17c0d9` | Footprint gate walks every generated file; its test times out | `scripts/check_footprint.py` and the test are untouched by both commits; the tree simply grew past 120 s |
| `c4f0a7b2` | Handshake capture written to the system temp dir | `capture()` has always defaulted to `gettempdir()`; the change fixed *which file* is checked, not where it is written |
| `9d3be614` | Captured handshake records `"Target Network"` as the ESSID | The literal predates both commits, in all four construction sites |
| `0b5c7f31` | `.ab` payload copy ignores the extraction budget | The branch was rewritten for the header offset; the unbounded copy was in the version before it (`f.write(src.read())`) |

### Blast radius, counted

| Changed symbol | Callers before | Callers after | Note |
|---|---|---|---|
| `copy_entry_bounded` | new | 2 production (`safe_extract_zip`, tar backup) + tests | one implementation, two formats |
| `read_ab_header` | new | 2 (`_decrypt_backup`, `_extract_raw_backup`) | `analyze_backup` keeps its tolerant parser on purpose |
| `KeystoreInventory` | 1 constructor | 1 constructor + 2 tests | new fields are required; the one test double that lacked them was updated |
| `_last_entry_hash` | 1 caller | 1 caller | tail read replaces the full scan |
| `_check_handshake` | 2 internal callers | 1 internal caller via `_check_capture_prefix` | returns an enum; 7 stubs/calls updated |
| `_discover_bundle_filters` | 1 caller | 1 caller | returns a fourth `error` element |
| `parse_keystore2_sqlite` | 2 callers | 2 callers | optional `log` keyword only |

No public Python or Rust API changed; `dfs/dfs_core.pyi` is untouched and the 52/52 FFI
surface still matches.

**What the change leaves undone.** The `--help` half of the CLI performance fix, and the
capture destination — both are findings above, not missing paperwork. `CHANGELOG.md` has
an `[Unreleased]` entry for every behaviour change, the new tests cover each one, and the
generated corpus was regenerated through its script rather than edited.

Verdict: no regression in 83 files beyond the two listed; the red gate is pre-existing.

---

## Mode: `spec`

### Standards

Checked against `AGENTS.md`:

| Rule | Status |
|---|---|
| 1 — anchor to the workspace | Conforming: every edit is under the root. |
| 2 — project virtualenv | Conforming: every command ran `./.venv/Scripts/python.exe`. |
| 3 — test first | Conforming: each behavioural change lands with a test that fails without it; eight new test modules were added across the two commits. |
| 4 — failure ≠ empty | Improved: keystore, case integrity and authorization write now carry `failed`/`unavailable` states; one false-positive remains (`e83a5b47`). |
| 5 — track plan updated | Conforming for the files touched; the audit reports are not a conductor track. |
| 6 — generated files | Conforming: the corpus was regenerated by `scripts/gen_fuzz_corpus.py`; `--check` exits 0. |
| 7 — Python↔Rust contract | Conforming: no Rust change, `dfs_core.pyi` untouched. |
| 8 — commit + changelog | Conforming: two commits, `[Unreleased]` covers every user-facing behaviour change. |

**Standards: 1 issue, worst = the suite is not green under its own configured timeout
(`4a17c0d9`).** That is the "tests pass" expectation every rule above is verified by.

### Spec

The originating spec is `AUDIT_Dfs_REPO_20261024.md` (12 findings + 1 needs-validation)
and `AUDIT_Dfs_SECURITY_20261024.md` (4 findings). Checked one by one:

| Spec item | Implemented | Evidence |
|---|---|---|
| Corpus host independence | yes | pinned addresses, six seeds regenerated, `--check` 0, Rust corpus replay 4/4 |
| Keystore read failure | yes | `parse_keystore2_sqlite(..., log=)`, `status`/`acquisition_errors`; corrupt-database test |
| Integrity tab three states | yes | `unavailable` warning, table suppressed; GUI test |
| Authorization record failure | yes | banner + log + `authorization_record` in the result; GUI test |
| Missing tshark ≠ timeout | yes | `HandshakeCheck`, `FAILED` with the tool named; test records `time.sleep` calls |
| `..` as component, not substring | yes | `assets/a..b.js` accepted, traversal still refused |
| Tar extraction budget | yes | shared `copy_entry_bounded`; boundary test |
| AB header, four lines | yes | `read_ab_header`, encrypted payload refused; tests |
| CLI cold start | **partly** | `--version` 1,597 → 353 ms; `--help` still 1.7–2.0 s (`7c1de9a0`) |
| Auth-log append cost | yes | tail read; appends flat at 11.3–12.0 ms from 100 to 800 records |
| Bundle filters on manifest failure | yes | warning + acknowledgement gate; GUI test |
| Single 8 MB ceiling | yes | `_code_signals` aliases `_archive_reads.MAX_ENTRY_BYTES`; identity test |
| NV1 — capture file naming | yes | discovery of `<prefix>*.cap`; `-01.cap` test |

Behaviour beyond the spec — the keystore artifact fields, table-name quoting, auth-log
mode, `HandshakeCheck` export — is recorded in `CHANGELOG.md`, so it is documented work,
not silent scope creep.

**Spec: 12 of 13 fully met, 1 partly; worst = the `--help` half of the CLI item.**

The axes stay separate: the standards issue is the project's own gate, the spec issue is
one line of a fix. Neither outranks the other across axes.

---

## Mode: `perf`

Symptoms examined: CLI cold start, the audit-trail write, the footprint gate, and the
corpus guard.

| Path | Measurement | Verdict |
|---|---|---|
| `dfs --version` (import + run) | **353 ms** wall (three runs: 353/355/361), `dfs_headless_cli.main` import **198 ms** | fixed; was 1,597 ms with a 597 ms `dfs.core.adb` import |
| `dfs --help` (CliRunner, import + render) | **1,962 ms**, and `-X importtime` records one `dfs.core.adb` import | **finding** `7c1de9a0` |
| `auth_log.append_auth_record` | 11.96 ms/append for the first 100, **11.27 ms at 600 more (800 total)**; chain verifies | fixed; was 16.0 ms and growing at 800 |
| `check_footprint.source_files()` | **54.54 s** for 935 files | **finding** `4a17c0d9`, and the red gate |
| `gen_fuzz_corpus.py --check` | 1,400 ms, 28 seeds | acceptable for a packaging guard |

**Unmeasured, not claimed:** SQLite bulk reads, report rendering, GUI table population,
and the Rust parsers were not profiled this pass. No speed-up is claimed for them.

---

## Mode: `ui`

Flows walked from source (no screenshots; offscreen rendering only):

1. Open a case → **Manifest viewer** → *Integrity* tab.
2. Run a confirm-gated action → result view → authorization write.
3. Case → **Export bundle** → filter dialog → export.
4. Lab-mode **Wi-Fi handshake capture** → result line + case JSON.

Required states per surface: loading, empty, error, partial.

| Surface | States | Assessment |
|---|---|---|
| Integrity tab | computed / unavailable / case-not-loaded | complete; the unavailable state is a warning naming the error, with the numeric table suppressed, and an accessible description that says the evidence is unverified |
| Authorization write | success / failure | complete; the failure adds an error banner, a log line naming the path, and `authorization_record.ok = false` in the result |
| Bundle export filters | readable / unreadable | complete; the warning states the export will include every artifact and Export stays disabled until acknowledged |
| Handshake capture result | success / failure | **incomplete**: on success the UI prints "Handshake captured successfully!" with a path under the system temp directory (`c4f0a7b2`), and the case JSON carries the ESSID `"Target Network"` (`9d3be614`). Both are presented as observations. |

**Accessibility risks tied to evidence:** the new warnings carry `setAccessibleName` and
description, but the app still announces status only as visible text (no accessible
status-message event), so a screen-reader user is not told that an authorization record
failed to write. This is pre-existing across every banner and is noted once, not counted.

**Limits:** judged from source; keyboard order, focus restoration and real screen-reader
output were not exercised. Screenshots were not taken.

---

## Mode: `release`

**Gate result: BLOCK.**

### Conditions

1. **The suite is red under its configured per-test timeout.**
   `pytest -q` (GUI offscreen) exits **1**: `tests/unit/test_footprint_policy.py:133`
   times out at `pyproject.toml:81` (`timeout = 120`) because each of its four
   `policy.main()` calls walks the whole generated tree (`scripts/check_footprint.py:198`,
   measured 54.54 s per walk). The same suite with `-p no:timeout` exits **0**, so the
   defect is the walk, not the assertions.
2. **The primary Wi-Fi capture artifact leaves the case** (`c4f0a7b2`): the `.cap` is
   written to the system temp directory and the case holds only a path to it. A forensic
   tool that cannot guarantee its own collected evidence is inside the bundle is not
   ready to ship.

### Passing evidence

| Check | Command | Result |
|---|---|---|
| Lint | `python -m ruff check .` | exit 0, "All checks passed" |
| Format | `python -m ruff format --check .` | exit 0, 678 files |
| Types | `ty check` | exit 0, "All checks passed" |
| Corpus guard | `python scripts/gen_fuzz_corpus.py --check` | exit 0, 28 seeds match |
| Rust corpus replay | `cargo test --test fuzz_corpus` | 4 passed |
| Version | `dfs --version` | `KokertechDFS v1.1.0 (engine dfs v1.1.0)`; matches `pyproject.toml`, `kokertechdfs/pyproject.toml`, `dfs/__init__.py`, `dfs-core/Cargo.toml` |
| CI permissions | `.github/workflows/ci.yml:27`, `fuzz.yml:39` | `contents: read` in both |
| CI action pins | inspection of both workflows | every `uses:` is a 40-hex commit with a tag comment |
| Lockfile | `ci.yml` sync steps | `uv sync --locked` |
| Changelog | `CHANGELOG.md` | `[Unreleased]` covers every behaviour change in both commits |

### Not checked

- `pip-audit`, `bandit` and the packaging footprint command itself (the gate is the
  finding; running it takes 54 s per invocation).
- A build from a clean checkout, the wheel contents, and rollback.
- The suite's final count line is not printed by this configuration; pass counts are
  therefore not quoted. Exit status is.

Verdict: **block** — make the footprint walk cheap enough for its own test, and keep the
handshake capture inside the case, before this ships.

---

## Coverage

| Mode | Files | Treatment |
|---|---|---|
| `diff` | 83 changed files | every hunk read, both sides where code moved |
| `spec` | `AGENTS.md`, the two 2026-10-24 audits, `CHANGELOG.md`, `pyproject.toml`, both workflows | full |
| `perf` | `dfs_headless_cli/main.py`, `kokertechdfs/auth_log.py`, `scripts/check_footprint.py`, `scripts/gen_fuzz_corpus.py` | measured |
| `ui` | 4 widget/CLI surfaces (`manifest_viewer`, `module_window`, `export_dialog`, `exploit/wifi`) | read around the claims |
| `release` | the suite, both workflows, manifests, `CHANGELOG.md`, `uv.lock` presence | executed / inspected |

Not read: the report renderers, the TUI, and 23 of the 29 exploitation modules. The
`repo` and `security` artifacts carry their own ledgers.

**Coverage:** 83/83 changed files, 4 of 4 named UI flows, 5 of 5 measured perf paths; no
screenshot and no device-backed path.

Verdict: the code change meets its spec except for `dfs --help`; the release gate is red
on a pre-existing walk and on the capture destination.
Not checked: clean-checkout build, packaging, and anything needing a Linux capture host.
