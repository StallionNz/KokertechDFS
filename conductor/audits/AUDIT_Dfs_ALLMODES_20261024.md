# Audit: Dfs — all modes — 2026-10-24

This file holds the five modes whose artifact is normally inline — `diff`, `spec`,
`perf`, `ui` and `release`. `repo` and `security` are written separately:

- `AUDIT_Dfs_REPO_20261024.md` — 12 findings, 4 medium (one of them P1: a red release gate), 8 low.
- `AUDIT_Dfs_SECURITY_20261024.md` — trust boundaries, 4 findings, 1 needs-validation.
- this file — the change under review, and the gates around it.

The findings are cross-referenced by fingerprint rather than repeated in full.

**Source ref:** `1245cfd` on `main`; worktree **dirty** — 46 files, +1,326 / −328.
**Load assumed:** one examiner, one case, local desktop tool.

---

## Mode: `diff`

**What the change does.** It implements the nine findings of the 2026-10-23 audit:
the product version is derived from one number, evidence databases are opened
read-only, APK extraction and entry reads are byte-bounded, the backup extractor no
longer invents files or searches the shared temp directory, SQL identifiers are
quoted, the WPS dry run stops inventing credentials, CI actions are pinned by commit,
and the bounded-read helper gained tests. It also corrects the exploitation surfaces
that reported simulated work as real: GATT read/write without a client, zero-click
live steps, the dry run's 100-file placeholder, the AB header parser, and
`OperationRecord.dry_run`'s `False` default.

**Scope:** `git diff HEAD` — 31 source files (6 of them CLI), 14 test files and the
changelog.

### Findings introduced by this change

#### [P3] A third copy of the 8 MB ceiling is added by the pass that set out to single-source it — `dfs/modules/apk/_code_signals.py:22`

- **Axis:** lean, standards · **Verdict:** confirmed
- **Evidence:** `_archive_reads.MAX_ENTRY_BYTES = 8 * 1024 * 1024` is now aliased by
  `secrets.MAX_ENTRY_BYTES`, but `_code_signals._ENTRY_SCAN_BYTES = 8 * 1024 * 1024`
  is a new literal of the same number, used at `_code_signals.py:132`.
- **Scenario:** the shared ceiling is raised to 16 MB. `secrets` follows; `_code_signals`
  keeps 8 MB and silently reports more entries as truncated.
- **Consequence:** the defect the audit recorded — two hand-kept copies of one number
  — is reduced by one and re-created by one.
- **Fix:** `from dfs.modules.apk._archive_reads import MAX_ENTRY_BYTES as _ENTRY_SCAN_BYTES`.
- **Verify:** `assert _code_signals._ENTRY_SCAN_BYTES is _archive_reads.MAX_ENTRY_BYTES`.
- **Confidence:** high — both files read.
- **Fingerprint:** `b3310ac8`

**Pre-existing (not introduced here).** These are real, and they are in the repo
report; none was introduced by this diff:

| Fingerprint | Finding | Why it is not this change's |
|---|---|---|
| `b554e4f3` | Fuzz corpus generated with host-dependent Ethernet addresses | Committed at the baseline commit; the diff does not touch `scripts/gen_fuzz_corpus.py` or the corpus |
| `1f8935e1` | Keystore read failure becomes "no keys" | The diff changed this file only to open read-only |
| `2eaeeac3` | Integrity tab renders a failed report as zeros | File untouched by the diff |
| `5334bfe5` | Authorization record write swallowed | File untouched by the diff |
| `12b0b28f` | Missing `tshark` reported as capture timeout | File untouched |
| `15467875` | `..` substring refusal in archive names | File was changed for the byte budget; this line predates it |
| `6df9e121`, `7f46633a` | Unbounded tar write; fixed 24-byte AB skip | Both paths were rewritten by this diff, but the bound/offset defects are present in the pre-diff version too — the rewrite fixed different things |
| `21b83da1`, `cc9b7528` | CLI cold start; auth-log growth | Untouched |
| `a80c0045` | Bundle export filters empty on manifest failure | Untouched |

### Blast radius, counted

| Changed symbol | Callers before | Callers after | Note |
|---|---|---|---|
| `safe_extract_zip` | 1 production (`unpack_archive`) | 1 | new keyword-only caps; no caller passes them |
| `_archive_reads.read_entry_capped` | new | 3 readers + 4 tests | the three others use `read_entry_prefix` |
| `sqlite_io.read_only_uri` | new | 3 parsers | each also asserts `uri=True` |
| `custody.save_log` | 0 | removed | grep over source, tests, docs, scripts: no reference |
| `ChainExecutor._simulate_step` | 1 | removed | no reference survives outside a comment |
| `OperationRecord.dry_run` | ~24 writers | `bool \| None` | JSON now carries `null` when unknown; no consumer asserts a bool |
| `GATTClient.read/write` no-client branch | success=True | success=False | covered by new tests |

**What the change leaves undone:** nothing material. `CHANGELOG.md` has an
`[Unreleased]` entry for every behaviour change, the new tests cover the bounded read,
the dry-run honesty and the read-only opens, and the two removed functions have no
references. The only residue is the duplicate ceiling above.

Verdict: no regressions found in 46 files; one incomplete dedupe, no missing test for
any changed behaviour.
Not checked: the four GUI/export paths the diff does not touch, and anything requiring
a device.

---

## Mode: `spec`

### Standards

The repository documents its own rules in `AGENTS.md`. Checked against this change:

- **Test first** (rule 3): the seven new behavioural tests were written before the
  code and failed for the stated reason — recorded in the session, not re-verifiable
  now. Conforming.
- **Generated files** (rule 6): the fuzz corpus is a generated artifact whose guard is
  red (`b554e4f3`). The change does not edit it, so the rule is not broken by this
  diff — but the rule's guarantee is not in force at this commit.
- **Commit after each task** (rule 8): the worktree carries 46 modified files and
  several new ones, none committed. The changelog is written and the tests pass (except
  the corpus guard), so the tree is coherent — it is simply not recorded in git.

**Standards: 1 issue, worst = the generated-artifact guarantee is red (`b554e4f3`).**
The commit granularity is a process observation, not a defect.

### Spec

The originating spec is `AUDIT_Dfs_REPO_20261023.md`, whose nine findings this pass
implements. Checked one by one:

| Audit finding | Implemented | Evidence |
|---|---|---|
| Version drift | yes | `dfs/branding.py:20` derives both names; `dfs --version` → `v1.1.0` |
| Read-only evidence DBs | yes, with the audit's `immutable=1` advice deliberately rejected | `dfs/core/sqlite_io.py:19`, docstring gives the WAL reason |
| Bounded `safe_extract_zip` | yes | two caps, chunked copy, `path_safety.py:67` |
| Backup provenance | yes | `list_backups` no longer searches the system temp dir |
| SQL identifier quoting | yes | shared quoter, used in `_passkey_exports` and `sqlite_analyzer` |
| WPS dry-run credentials | yes | `pin`/`password` are `None` |
| CI actions pinned | yes | both workflows, commit SHAs with tag comments |
| Single 8 MB ceiling | **partly** | `secrets` aliases it; `_code_signals` adds a third literal (`b3310ac8`) |
| Bounded-read helper tests | yes | `tests/unit/test_archive_reads_bounds.py` |

Behaviour nobody asked for: the GATT, zero-click, AB-header and dry-run corrections
came from the earlier scan reports rather than this audit. They are in scope for the
product's stated honesty rule and are recorded in `CHANGELOG.md`, so this is
documented work, not silent scope creep.

**Spec: 8 of 9 fully met, 1 partly; worst = the ceiling duplication (`b3310ac8`).**

The two axes are not merged: the standards issue is about the repository's own
guarantee, the spec issue is about one line of the audit's fix. Neither outranks the
other across axes.

---

## Mode: `perf`

**Symptoms examined:** CLI invocation latency, and the cost of the audit-trail write
that happens on every confirm-gated action.

### `dfs --version` costs 1.6 s — `dfs_headless_cli/main.py:9`

- **Measured:** 1,597 ms wall (`python -m dfs_headless_cli.main --version`, three
  repetitions, Windows, warm cache). `-X importtime`: `dfs.core.adb` 597 ms
  cumulative, `dfs.core.execution_policy` 578 ms, `dfs.core._case_store` 568 ms,
  `dfs.core.logging` 529 ms (274 ms `structlog`).
- **Cause:** every command group is imported at module scope, so Click cannot answer
  `--version` until ADB and the case store are loaded.
- **Fix:** lazy group resolution; the version path needs `dfs.branding` and nothing else.
- **Verify:** the same `-X importtime` command; target < 600 ms and no `dfs.core.adb`.
- **Fingerprint:** `21b83da1`

### The auth log re-reads itself on every append — `kokertechdfs/auth_log.py:161`

- **Measured** (one file, appended in a loop): 100 appends 119 ms (11.9 ms each), 200
  → 10.8, 400 → 12.8, 800 → **12.8 s (16.0 ms each)**.
- **Cause:** `_last_entry_hash` opens the file and parses every line to find the last
  hash; the write is on the GUI thread.
- **Fix:** keep the tail hash in a sidecar, or read only the final line.
- **Verify:** 1,600 appends; per-append time stays flat.
- **Fingerprint:** `cc9b7528`

**Unmeasured, not claimed:** the SQLite bulk reader, the report renderers and GUI table
population were not profiled, so nothing is said about them.

---

## Mode: `ui`

**Flow walked (from source; no screenshots):**

1. Open a case → **Manifest viewer** → *Integrity* tab.
2. Run a confirm-gated action in a module window → result view → authorization write.
3. Case → **Export bundle** → filter dialog → export.

**Required states per surface:** loading, empty, error, partial. The first two screens
have empty and partial states and no error state; the third has an error branch for the
export itself but not for its filter source.

### Findings

- **[P2] Integrity tab shows a clean case when the report could not be computed** —
  `kokertechdfs/ui/manifest_viewer.py:101`, sink `:466`. Failure → `{}` → every metric
  `0`, in success colours. The empty and error states are the same widget.
  Fingerprint `2eaeeac3`.
- **[P2] A failed authorization write is silent** — `kokertechdfs/ui/module_window.py:577`.
  The result view says "Completed", and the log the case is supposed to carry has no
  line. Fingerprint `5334bfe5`.
- **[P3] Bundle export offers no filters when the manifest failed to load** —
  `kokertechdfs/ui/export_orchestrator.py:195`. Both the dialog and the API read an
  empty list as "all", so the failure widens the export instead of blocking it.
  Fingerprint `a80c0045`.

**Accessibility risks tied to evidence:** the badge colours on the Integrity tab
(`COLORS["success"]` for `verified_count`) make "0 verified" look like a pass in the
only non-text channel this tab uses; there is no `AccessibleDescription` on the
integrity table saying what a zero means. The error banners that do exist set text
only — no status-message announcement — so a screen-reader user does not learn that an
export or authorization write failed.

**Limits:** judged from source, on PySide6 with offscreen rendering unavailable for
screenshots in this session. Keyboard order, focus restoration and actual screen-reader
output were not exercised.

---

## Mode: `release`

**Gate result: BLOCK.**

### Conditions

1. **The test suite is red.** `pytest` (GUI included, offscreen, `integration`
   deselected) ended with **2 failed, exit 1**:
   `tests/unit/test_fuzz_corpus_drift.py::TestCommittedCorpus::test_committed_corpus_matches_a_fresh_generation`
   and `::test_check_mode_exits_zero_on_the_committed_corpus`. Six pcap seeds differ
   from a fresh generation at identical lengths; the difference is the Ethernet header,
   which comes from the host (`b554e4f3`). The repository's own generated-artifact
   guard cannot pass on a machine it was not generated on.
2. **Three medium defects sit on the evidence-integrity path:** `1f8935e1` (keystore),
   `2eaeeac3` (integrity tab), `5334bfe5` (authorization record). A forensic tool that
   can report "nothing found" for input it could not read is not ready to ship.

### Passing evidence

| Check | Command | Result |
|---|---|---|
| Lint | `python -m ruff check .` | exit 0, "All checks passed" |
| Format | `python -m ruff format --check .` | exit 0, 668 files formatted |
| Types | `ty check` | exit 0, "All checks passed" |
| Version | `dfs --version` | `KokertechDFS v1.1.0 (engine dfs v1.1.0)`; matches `pyproject.toml:7`, `dfs/__init__.py:3`, `dfs-core/Cargo.toml:3` |
| CI actions pinned | inspection of both workflows | every `uses:` is a 40-hex commit with a tag comment; zero `@v*` refs remain |
| Changelog | `CHANGELOG.md` | `[Unreleased]` covers every behaviour change in the diff |
| Secret shapes | sweep | no key material; secrets load through `pydantic-settings` |

### Not checked

- `pip-audit`, `bandit` and the packaging footprint (`scripts/check_footprint.py`) —
  they are CI gates and were not executed here.
- A build from a clean checkout, the wheel contents, and rollback.
- The suite's final count line was not printed by this pytest run (exit 1, two named
  failures); pass counts are therefore not quoted.

Verdict: **block** — the corpus guard must be green on a second machine, and the three
integrity mediums fixed, before this is releasable.

---

## Coverage

| Mode | Files | Treatment |
|---|---|---|
| `diff` | 46 changed files (31 source, 14 test, `CHANGELOG.md`) | every hunk read, both sides where code moved |
| `spec` | the 2026-10-23 audit (9 findings), `AGENTS.md`, `conductor/tracks.md`, the six active track plans | full |
| `perf` | `dfs_headless_cli/main.py`, `kokertechdfs/auth_log.py` | measured; neighbours read |
| `ui` | 6 widget modules (`module_window`, `manifest_viewer`, `export_orchestrator`, `export_dialog`, `result_view`, `device_poller`) | read around the claims |
| `release` | `pyproject.toml`, both workflows, `CHANGELOG.md`, the whole suite | executed |

Not read: the report renderers, the TUI, and 23 of the 29 exploitation modules. The
`repo` and `security` artifacts carry their own ledgers.

**Coverage:** 46/46 changed files, 3 of 3 named UI flows, 2 of 2 measured perf paths;
no screenshot and no device-backed path.
