# Audit — `project-xray-deep-scan-triscale-audit`

| | |
|---|---|
| **Audit date** | 2026-10-30 |
| **Target** | `.agents/skills/project-xray-deep-scan-triscale-audit/` — 8 files, 2,242 lines: `SKILL.md` 308, four references 708, `scripts/xray_sweep.py` 1,007, `scripts/check_report_citations.py` 164, `evals/evals.json` 55 |
| **Ran against** | `Dfs` at `3b3d4eb`, clean tree · a purpose-built fixture tree · the three `SCAN_REPORT_Dfs_*.md` this skill has already produced here |
| **Method** | read every line of the skill; ran both scripts on the fixture and on this repo; queried the resulting `inventory.json`; ran the report validator against a report written to have no content |
| **Verdict** | The strongest design of the local audit skills, undermined by three wrong mechanical claims the reader cannot see and a final gate that cannot fail. Repair it rather than replace it. |

This audits the skill, not the project — the findings below are about the tool's
correctness and its process, and none of them is a finding about `Dfs`'s code.

## What the skill gets right, and should keep

- **The three ideas in §0 are correct.** Coverage split into a mechanical half and
  a semantic half, evidence as the price of a finding, and three passes whose value
  comes from the personas disagreeing. Most review skills silently sample; this one
  publishes the split.
- **The credential rule** (`SKILL.md:75-77`) — record path, line and pattern name,
  never the value — is right and is honoured by the scanner
  (`xray_sweep.py:626-636` appends no match text).
- **Tiering with public disclosure.** `bulk_dirs` in the digest plus `--force-include`
  (`xray_sweep.py:58-77`, `:955`) is exactly the right shape for a coverage claim:
  what was skipped is visible, and re-includable.
- **Placeholder suppression** (`PLACEHOLDER`, `xray_sweep.py:193`) keeps
  `.env.example` out of the credential list; verified — a fixture with
  `API_KEY=your_api_key_here` produced zero credential sites.
- **The conductor bridge's "never auto-scaffold"** rule (`conductor-bridge.md:48`)
  and the portable handoff table for projects without conductor.
- **Read order, not alphabetical order** for Tier 1 (`xray_sweep.py:923`), and
  the digest's `Not covered at all` line in the template.

---

## A. Mechanical defects, proven by running it

### F-1 · high · The "in source" character table is fed by documentation

`SOURCE_EXT_LANGS` is built from **every** language in the extension map, not from
the set of source extensions:

```python
SOURCE_EXT_LANGS = set(LANG_BY_EXT.values())      # xray_sweep.py:941
```

That set contains `markdown`, `json`, `yaml`, `toml`, `rst`, `text`, `csv`, `xml`,
`svg`, `pcap` — so the prose/code split at `xray_sweep.py:566` can never take its
`else` branch. The comment directly above it states the intent the code fails:

```python
# Smart quotes and em dashes in prose are normal; ... Keep the two
# apart so real hits are not buried under 100 markdown files.   # :560-563
if lang in SOURCE_EXT_LANGS:
    anomalies["suspicious_punct_in_code"].append(entry)          # :566
else:
    anomalies["suspicious_punct"].append(entry)
```

**Evidence.** Fixture, one 34-byte `docs/notes.md` containing an em dash and a right
single quote, no source file with either:

```
| suspicious_punct_in_code | 1 | smart quotes / NBSP / dashes **inside source** |
| suspicious_punct          | 0 | same characters in prose/docs (usually fine)   |
**1 source files** carry them (real risk - a smart quote inside a compared string is a silent bug).
Examples: docs/notes.md [right single quote x1, em dash x1]
```

Full repo run: `suspicious_punct_in_code` by extension = `.md` 47, `.py` 5,
`.html` 3, `.yml` 2, `.txt` 2, `.json` 1 — the prose bucket got 11 entries.

**Consequence.** Report §5.1 tells the reader that five Python files and forty-seven
Markdown files are "real risk"; the one real hit is buried exactly as the comment
warned. The same set drives `non_ascii_letters` (`:581`), `no_final_newline`
(`:606`) and the credential scope (`:625`, where the trailing
`or lang in ("markdown", "yaml", ...)` is now redundant).

**Fix.** Build the constant from the source extensions:
`CODE_LANGS = {LANG_BY_EXT[e] for e in SOURCE_EXT if e in LANG_BY_EXT}` and use it at
`:566`, `:581`, `:606`, `:625`. Then a Markdown file with curly quotes lands in
`suspicious_punct`, and the `in_code` table means what it says.

### F-2 · high · "Duplicate content" is a hash of the first 2 MB

```python
data = fh.read(args.max_text_bytes + 1)      # :473 — 2 MB + 1 byte
if do_hash and data:
    digest = hashlib.sha256(data).hexdigest()  # :477 — hashes that prefix
rec["sha256"] = digest[:16]                    # :479 — 64 bits, labelled sha256
```

Files between 2 MB (`--max-text-bytes`) and 32 MB (`--hash-cap`) are compared on a
prefix and reported as duplicates of anything sharing that prefix; files above 32 MB
are never hashed and silently absent from the duplicate table.

**Evidence.** Fixture: two Python files, 2,000,013 bytes each, identical except for
their last line (`print('one')` / `print('two')`):

```
Duplicate content: 1 hash group(s), ~2.0MB in redundant copies.
* `src/one.py` == 1 other copy(ies) (2.0MB each)
```

Repo run: 40 groups "~30.5 MB in redundant copies", of which 2 groups have members
larger than the hash window — i.e. claims about deleting bytes that were never
compared.

**Consequence.** A report can instruct a reader to delete a file that is not a
duplicate, or to treat a forged pair as identical. This is the one class of finding
where being wrong destroys evidence rather than wasting time.

**Fix.** Stream-hash the whole file up to `--hash-cap` in chunks; record
`hash_scope: "full" | "prefix:2000001"` per record and refuse to group across
scopes; export `unhashed_over_cap: [paths]` so the digest can say what was excluded.
Rename the field to `sha256_16` or store the full digest.

### F-3 · high · The walk ignores `.gitignore`, so coverage describes the workstation

`walk_tree` (`xray_sweep.py:311-410`) has no git awareness; skipping is a hardcoded
`BULK_DIRS` set (`:58-77`) that lists `.venv`, `.venv311`, `node_modules`, `target`,
`dist`, `build` — but not a versioned virtualenv, a scratch directory, or this
repo's `_audit*/` and `.rustbin/`.

**Evidence.** Full run on this repo: **3,053 files / 1,071 MB in 88 s**, of which
**1,837 files / 1,016 MB (95%) are gitignored** — `.scratch` 489 MB, `_audit5`
393 MB, `.venv-312` 87.6 MB, `.rustbin` 38.4 MB. The project's own `dfs/` is 44.5 MB.
The three shipped reports say 737 Tier-1 files; the same command today says 928.

**Consequence.** Every headline number in the report — total walked, bytes, largest
files, duplicate bytes, marker debt, host list, `untested_source` — is dominated by
state that is not in the project and differs per machine. Two scans of the same
commit on two machines produce different coverage ledgers, which defeats the skill's
central claim that the numbers can be re-derived.

**Fix.** Default the file set to `git ls-files -z` plus `--include-untracked` to add
working-tree files; keep the `BULK_DIRS` walk as the fallback for non-git trees.
Record `file_set: "tracked" | "worktree"` in the inventory and in the report header,
because a "worktree" scan must not be compared with a "tracked" one.

### F-4 · high · The report validator cannot fail

`check_report_citations.py` treats the required sections and the four tags as
substrings anywhere in the document:

```python
lower = text.lower()
missing_sections = [label for label, pat in REQUIRED_SECTIONS if not re.search(pat, lower)]  # :139-140
missing_tags = [t for t in REQUIRED_TAGS if t not in text]                                  # :141
```

The report template's own §0 legend lists all four tags verbatim
(`report-template.md:23-26`), so **any report copied from the template passes the tag
check no matter what it contains**, and a prose sentence naming "coverage ledger" and
"pass c" satisfies the section check.

**Evidence.** A nine-line report containing one meaningless citation
(`docs/USER_MANUAL.md:12`), zero findings, and the eleven section names in one
sentence:

```
citations checked: 1 (unique: 1)
all citations resolve; required sections and tags present
exit=0
```

**Consequence.** The last gate before delivery — the one the skill calls "the last
chance to catch the failure mode that discredits an otherwise good audit"
(`SKILL.md:258-268`) — approves an empty report. The skill's own eval asserts
"`check_report_citations.py` exits 0" as its quality criterion for
`evals/evals.json:21`, so the eval inherits the same vacuity.

**Fix.** Port the heading logic the sibling skill already has
(`.agents/skills/universal-audit-review/scripts/check_citations.py:128-162` matches
`^#{1,6}` headings and searches titles, not bodies). Then: require the four tag
*headings* under §6 and count the finding records beneath each; require every finding
to carry `Evidence`, `Consequence`, `Confidence`, `Impact / Effort / Risk`,
`Proposed change` and `Verify with`; require the §8.4 table to reference finding IDs
that exist; and check content, not just line existence — a finding may quote a
backticked fragment, and the checker verifies the fragment appears on the cited line
(this repo's own rule: `conductor/tool_use_rules.md:77`, "a line-existence check is
not a content check").

---

## B. Guarantees that cannot fail

### F-5 · high · 1,171 lines of deterministic tooling with no test, and evals that cannot run

The skill ships two scripts (1,007 + 164 lines) and no test of either. `evals.json`
is prose: `"files": []` on all three cases, and its first case asserts against a
`logparse` fixture repository that exists nowhere — `grep -rn logparse` finds only
`evals/evals.json` itself. Nothing in the repo or the skill runs `evals.json`.

This repository's first core rule is "write the test first"
(`AGENTS.md` core rule 3). The one component of this skill that is pure function —
tiering, classification, hashing, secret suppression, citation resolution — is the
one with no executable check, which is why F-1, F-2 and F-4 shipped and stay shipped
through three scans.

**Fix.** Add `evals/fixtures/logparse/` (a dozen files: source, docs, a binary, a
CRLF file, a zero-width space, a placeholder credential, a 2 MB prefix-identical
pair, an untested module) and `tests/test_sweep.py` / `tests/test_citations.py`
asserting the contract: tier assignment, `suspicious_punct` vs
`suspicious_punct_in_code`, full-file duplicate detection, placeholder suppression,
finding-field linting, and a report that *must* fail the validator. Name the command
in `SKILL.md` next to the scripts, since `.agents/` is gitignored and this cannot be
wired into CI (F-11).

### F-6 · medium · The test-gap signal exports the worst 60 paths, alphabetically

`untested` is built while iterating `sorted(files)` (`xray_sweep.py:422`) and then
exported truncated: `"untested_source": untested[:60]` (`:745`) with
`untested_source_count` 348. The template promises the opposite ordering —
"`highest-value first`" (`report-template.md:127-128`).

**Evidence.** Of the 60 exported paths, **56 are gitignored** (`.agents/` skill
scripts, `.scratch/` probes), because `.` sorts before everything: the report's
"highest-value first" list begins with `check_report_citations.py` and
`xray_sweep.py`. No project module appears at all.

**Consequence.** The signal is unusable as exported, and the digest sentence
"Test-gap signal: 348 Tier-1 source files ... First: ..." (`:842`) actively misleads.

**Fix.** Exclude non-project paths (F-3), sort by `bytes` descending, export the whole
list (or 200 + count), and label the signal for what it is: *name-based*, approximate.
For repos that ship a real mapping — here, `scripts/which_tests.py`, which resolves
imports, tags, names and path references — accept `--test-index <json>` and prefer it;
stem matching marks `dfs/core/case.py` uncovered when `tests/gui/test_auth_log.py`
imports it.

### F-7 · medium · The credential scan reads its own previous reports

The secret pass has no exclusion for `SCAN_REPORT_*.md`, so a report that correctly
describes a credential *shape* becomes a credential *site* in the next scan.

**Evidence.** The repo run records 4 hits inside `SCAN_REPORT_Dfs_20261016.md` and
`SCAN_REPORT_Dfs_20261020.md`.

**Consequence.** Findings echo forward without ever touching the tree; on a repo with
several scans the count inflates monotonically, and a later scan can "confirm" an
earlier report rather than the code.

**Fix.** Skip `SCAN_REPORT_*.md` and `_xray_scan/` in the secret pass, or tag those
records `origin: report` and count them separately.

### F-8 · medium · Licence and CI detection match any path

`licenses` is "any basename matching `licen[cs]e|copying`" (`:683`) and `ci_files` is
"any path containing `.github/workflows`" (`:684`), both computed over the
gitignore-blind walk.

**Evidence.** Repo run: `licenses: ['LICENSE', '_audit5/wireshark/COPYING.txt']`.

**Consequence.** A macro claim — "the project has a licence" or "CI is present" — can
rest on a vendored artefact in a scratch tree that is not in the repository.

**Fix.** Restrict both to the tracked file set and to paths at depth 0–2; report the
list, not a boolean, so the report has to name what it found.

---

## C. Rework — what the process lacks

### F-9 · high · No memory between scans: no finding IDs, no baseline diff

There are three reports in the repo root (`SCAN_REPORT_Dfs_20261016/1020/1021.md`,
152 KB total) and nothing that connects them. Findings are numbered inside one
document (`F-3`), renumbered in the next, and carry no status. The 2026-10-21 report
opens with a paragraph explaining that "the findings below are chosen to be the ones
those two scans left behind" — that paragraph is the entire dedupe mechanism, and it
is agent diligence, not a mechanism.

This repo already solved the same problem for the sibling skill: `conductor/audits/`
records a stable fingerprint per finding (`e0fbe802`, `d6369bff`) and a status row per
pass (`conductor/audits/README.md:49`).

**Consequence.** A reader cannot tell which findings are still open, the next scan
re-derives everything, and a "fourth scan" cannot prove it advanced.

**Fix.** Emit `_xray_scan/findings.json` with a fingerprint per finding (stable hash
of tag + area + the evidenced defect, not of prose), `status`, and the `verify with`
command. Add `check_report_citations.py --baseline <prior report|findings.json>` to
print **new / carried / resolved** and to fail when a fingerprint cited as resolved
is still reproducible. §1 of the template gets a `Carried over` column; the skill
gains a rule: a repeat scan must state the delta, not just the state.

### F-10 · medium · Every finding is proposed evidence; none is executed

The skill is read-only by design (`SKILL.md:79-82`), which is right. But that is
also why findings about behaviour are inferences: "the suite cannot run on a clean
machine", "the shipped artefact has drifted from source", "this call is quadratic" are
all asserted from files and never run. The template's `Verify with` field is the
place a reader would expect a recorded result, and it holds a command instead.

**Fix.** Add an optional Phase 6.5, *evidence runs*: read only, no mutation, an
allowlist of the project's declared gates (test, typecheck, lint, build, and a
doctor-style probe — this repo has `scripts/agent_doctor.py` and
`scripts/which_tests.py`), each recorded in §10 as command, exit status, and the first
three lines of output. Keep an explicit never-run list (network, device, destructive,
release). A finding whose consequence depends on runtime behaviour should cite the
run that shows it, or be labelled `inferred`.

### F-11 · medium · The skill is machine-local, unversioned, and cited by tracked records

`.gitignore:82-84` ignores `.agents/*`, so the tool is local-only, while its output is
committed, and `SCANNER_VERSION = "1.0.0"` (`xray_sweep.py:45`) has never moved. The
reports name `xray_sweep.py v1.0.0`, which identifies nothing.

**Consequence.** A clean checkout has the reports without the tool that produced them
— the exact problem `conductor/audits/README.md:86-88` calls out for
`universal-audit-review`. Worse, a scanner fix cannot be told apart from a scanner
regression in the next report.

**Fix.** Bump `SCANNER_VERSION` on every behavioural change, and have the digest and
report header record a content hash of both scripts (`sha256` of the file), so a report
names its tool as precisely as it names its commit. If the reports are to be trusted
long-term, export a tracked copy of the two scripts under `docs/` (or `tools/`) with a
`--check` drift guard, following the pattern already used for
`action_field_specs.py`.

---

## D. Small

### F-12 · low · Dead code, and the unused sets are the cause of F-1

`is_probably_binary` (`:282`) is never called. `SOURCE_EXT` (`:98`), `CONFIG_EXT`
(`:108`) and `DOC_EXT` (`:114`) are defined and never referenced —
`SOURCE_EXT_LANGS` was built from `LANG_BY_EXT` instead, which is precisely F-1.
`SYMBOL_RE["javascript"] = SYMBOL_RE["javascript"]` (`:243`) is a no-op. Fix: delete
the first and the last, and use the middle three as F-1 describes.

### F-13 · low · The commands assume a PATH `python`

`SKILL.md:46`, `:263` and `conductor-bridge.md:52` spell the invocation `python
<script>`. In this repo the rulebook requires the project interpreter
(`AGENTS.md` core rule 2, `./.venv/Scripts/python.exe`), and a bare `python` is
whatever the machine happens to have. Say "the project's own interpreter, not a PATH
`python`" once, in §1.

### F-14 · low · Focus runs collide in `_xray_scan/`

`SKILL.md:122-123` offers `--focus <subdir>` "per module; combine several into the
same report" without saying that every run defaults to the same `--out`, so the second
module's `digest.md` and `inventory.json` overwrite the first's. Say
`--out _xray_scan/<module>`.

### F-15 · low · §0's headline claims more than the scanner does

"`xray_sweep.py` walks every file, reads every byte, and profiles every character"
(`SKILL.md:21-22`) is false for bulk trees (not walked) and for files over
`--max-text-bytes` (read to 2 MB, not to the end), both of which §1 and Phase 3 do
disclose. This repo's central correctness property is that a limit must not be
presented as completeness (`AGENTS.md` core rule 4). Reword to "every file it did not
declare bulk, and every byte of the files it read", and let the ledger carry the rest.

---

## Ranked

| # | Finding | Impact | Effort | Why this rank |
|---|---|---|---|---|
| F-2 | Duplicate detection compares a 2 MB prefix | 5 | 1 | Only class of finding where being wrong destroys evidence |
| F-1 | Prose/code split never fires | 4 | 1 | 47 of 53 "real risk" hits are docs; one constant |
| F-3 | Walk ignores `.gitignore` | 4 | 2 | 95% of the scanned bytes are not in the project |
| F-4 | Report validator cannot fail | 4 | 2 | The gate approves an empty report; porting the sibling logic is most of the fix |
| F-6 | Test-gap list scrambled and truncated | 3 | 1 | Falls out of F-3 plus a sort key |
| F-5 | No tests; evals unexecutable | 3 | 3 | Prevents regression of F-1/F-2/F-4; the fixture is the work |
| F-9 | No cross-scan memory | 3 | 3 | Changes what a repeat scan is worth; fingerprints + baseline |
| F-7 | Secret scan reads its own reports | 3 | 1 | Feeds false credentials forward every scan |
| F-8 | Licence/CI match any path | 2 | 1 | Falls out of F-3 |
| F-10 | Findings never executed | 3 | 3 | Turns inference into evidence, but needs a never-run list to stay safe |
| F-11 | Skill unversioned and local | 2 | 2 | Affects every future report's provenance |
| F-12–15 | Dead code, `python`, focus collision, §0 wording | 1–2 | 1 | Hygiene |

## What I would do, in order

**P0 — the three wrong claims, with tests (≈ half a day).** F-1, F-2, F-3, and the
fixture from F-5 that proves each one: a `.md` with curly quotes, a prefix-identical
2 MB pair, a gitignored 50 MB scratch tree, and a report that must fail. Re-run the
sweep on this repo afterwards and re-derive the coverage ledger; the numbers will
change, which is the point.

**P1 — a gate that can fail, and a scan that remembers (≈ one day).** F-4 by porting
the heading logic and adding finding-field linting and optional quote verification;
F-9's `findings.json` plus `--baseline`; F-6, F-7, F-8 as one-line exclusions and
sorting changes.

**P2 — evidence and provenance (≈ one to two days).** F-10's optional evidence-run
phase with an allowlist and a never-run list; F-11's version bump, script hashes in
the header, and the tracked-copy decision; F-12–15 hygiene.

Nothing here requires changing the skill's shape: three scales, three passes, a
report in the root, a conductor bridge. The repairs are inside the two scripts and a
handful of sentences in `SKILL.md`.

---

## Status — P0 applied, 2026-10-30

Done in the local skill (`.agents/` is gitignored, so none of this is in a commit):
scanner `1.1.0`, four files touched — `scripts/xray_sweep.py`, `SKILL.md` §1, and a
new `tests/` directory.

| Finding | Change | What the same repo reports now |
|---|---|---|
| F-1 | `CODE_LANGS` = the `SOURCE_EXT` languages plus the markup ones; used at all four call sites. The credential pass lost its language gate and now covers every decoded text file, because a key pasted into a README is still a key | `suspicious_punct_in_code` **217** source files, `suspicious_punct` **181** docs — the split takes its `else` branch at last; the digest sentence no longer labels every in-code hit "real risk" |
| F-2 | The digest streams `sha256` over the whole file; `sha256` now holds the full digest; `unhashed_count` / `unhashed_over_cap` name what `--hash-cap` left out | 1 duplicate group / 0.0 MB (was 40 / 30.5 MB — ignored-tree pairs and 2 MB prefix collisions are now excluded by construction) |
| F-3 | `--file-set tracked` (default, `git ls-files`, `.gitignore` honoured) · `worktree` (adds untracked-but-unignored) · `walk` (everything, the automatic fallback for a tree without git). The applied mode is in the digest and the inventory, and an empty index falls back to the walk rather than reading as an empty project | **1,159 files / 10.3 MB** (was 3,053 / 1,071 MB, 95% of it ignored state); `untested_source` now begins with `dfs-core/fuzz/...` instead of the skill's own scripts |
| F-5 (partial) | `tests/test_sweep.py`, eight tests written before the change; six failed for their stated reason and pass after | `./.venv/Scripts/python.exe -m pytest .agents/skills/project-xray-deep-scan-triscale-audit/tests -q` → 8 passed |
| F-11 (partial) | `SCANNER_VERSION` → `1.1.0`, so a report can name the tool that produced it | header now reads `xray_sweep.py v1.1.0` |
| F-12 (partial) | `SOURCE_EXT` is load-bearing again (F-1 is built from it); `SOURCE_EXT_LANGS` deleted | — |

Still open: **F-4** (the validator that cannot fail), **F-6** (the exported list is
still alphabetically truncated — its contamination is gone, its ordering is not),
**F-7**, **F-8**, **F-9** (no finding identity between scans), **F-10**, the rest of
F-12 (`CONFIG_EXT` and `DOC_EXT` are still unused), and F-13–F-15.

Lint state after the change, stated plainly: `ruff check` reports 15 findings and
`ty check` 14 diagnostics, all at lines this pass did not touch (`B007`, `E741`,
`B033`, `C416`, `F541`, `UP017`, `UP031`; ty 747–824). The new tests are ruff-clean
and formatted. I did not reformat the script: a whole-file `ruff format` would bury
the five real changes, and that rewrite belongs with F-12's cleanup rather than here.

---

## Appendix — what was run, and what it returned

| Command (project interpreter, from `C:/Projects/Dfs`) | Result |
|---|---|
| `xray_sweep.py --root .scratch/xray-audit/fx --out … --stdout-digest` (fixture: 2 MB prefix-identical pair, `.md` with em dash, `.env.example` placeholder) | exit 0; "1 hash group(s), ~2.0MB"; `suspicious_punct_in_code` 1 / `suspicious_punct` 0, both from `docs/notes.md`; zero credential sites (placeholder suppressed, as designed) |
| `xray_sweep.py --root . --out .scratch/xray-audit/repo-scan` | exit 0, 88 s; 3,053 files / 1,071 MB; tiers 928 / 1,583 / 542; 53 invisible-char files; 23 credential sites |
| `git check-ignore -q` per top-level directory, cross-referenced with `inventory.json` | 1,837 files / 1,016 MB (95% of scanned bytes) are gitignored |
| `check_report_citations.py --report .scratch/xray-audit/fake_report.md --root .` (9-line report, no findings) | exit 0, "all citations resolve; required sections and tags present" |
| `check_report_citations.py --report SCAN_REPORT_Dfs_20261021.md --root .` | exit 0, 28 citations over 52,592 bytes |
| `grep -rn logparse` | matches only `evals/evals.json` — the eval fixture does not exist |

The fixture tree and scan outputs were removed after the audit; the commands above
recreate them. The P0 status section's numbers come from the same command run again
at `c6d69ff` after the change. Line citations are relative to
`.agents/skills/project-xray-deep-scan-triscale-audit/` (the paths are written short
because eleven skills in this tree ship a `SKILL.md`, so a bare basename is ambiguous
to the skill's own validator — see F-4). Line numbers refer to the skill as it stands
at this commit, and the skill is unversioned (F-11), so they can move.
