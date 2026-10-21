# Review & audit agent skills — GitHub survey

Researched 2026-10-21. Every claim below was read from the repository itself
(README, `SKILL.md`, file tree) over the GitHub REST API and
`raw.githubusercontent.com`, not from a blog or listicle. Star counts, licenses
and `pushed_at` are a snapshot of that day.

Purpose: pick the skills worth installing for **Dfs / KokertechDFS** — a Python
3.12+ forensics engine, a Rust native extension (`dfs-core/`), a PySide6 GUI, a
Click CLI, and a PowerShell module. The product's correctness property (never
encode "failed" as "empty") means a review skill that invents findings, or one
that hides its own coverage gaps, is worse than none.

---

## TL;DR

| Need | Winner | Why |
|---|---|---|
| **Audit** a codebase for real vulnerabilities | [`cloudflare/security-audit-skill`](https://github.com/cloudflare/security-audit-skill) | Only skill found with a machine-readable findings schema, zero-dependency validators **plus tests for the validators**, a coverage ledger, and adversarial (independent) verification of every confirmed finding. |
| **Review** a diff / PR / commit | [`trailofbits/skills` → `differential-review`](https://github.com/trailofbits/skills/tree/main/plugins/differential-review) | Git-history aware: blame on removed security code, quantitative blast radius, test-coverage check, explicit "coverage limits" honesty, adversarial modeler subagent. |
| Review **this repo's Rust crate** | `trailofbits/skills` → [`rust-review`](https://github.com/trailofbits/skills/tree/main/plugins/rust-review) | safe/unsafe boundary, FFI, panic-DoS, async runtime; SARIF out; coverage verified against a parse. |
| Checklist depth for **Python / Qt / Rust** | [`awesome-skills/code-review-skill`](https://github.com/awesome-skills/code-review-skill) | Has `python.md` (24.6 KB), `django.md`, `fastapi.md`, `qt.md`, `rust.md`, `c.md` references. Breadth, not method. |
| Minimum viable official review | [`openai/codex` review-agent](https://github.com/openai/codex/blob/main/codex-rs/skills/src/assets/samples/review-agent/SKILL.md) | 57 lines, read-only, defect-first, honours `AGENTS.md`. A bundled sample, not a marketplace skill. |

Recommendation for this repo: **Cloudflare for periodic audits, Trail of Bits
`differential-review` for per-change review, `rust-review` for `dfs-core/`**.
The three skills already in `.agents/skills/` (`ponytail-review`,
`ponytail-audit`, `project-xray-…`) stay useful; see "Overlap with what is
already here".

**Windows caveat, measured — read this before relying on the audit:**
`validate-findings.cjs` cannot run on native Windows at all
(`fs.constants.O_NOFOLLOW` / `O_NONBLOCK` are 0). The ledger validator is
unaffected. Consequence: on this machine the Cloudflare workflow can hunt and
report, but its Phase-4/5 schema gate cannot pass, so under its own rules every
finding stays `needs_validation`. Details and the run log are in "Installed
state" below.

---

## Candidates, measured

| Repo | ★ | License | Last push | What it actually is |
|---|---:|---|---|---|
| `cloudflare/security-audit-skill` | 34,148 | MIT | 2026-09-14 | One skill, 22 files, 6-phase audit |
| `trailofbits/skills` | 7,663 | CC-BY-SA-4.0 | 2026-10-20 | Marketplace, 97 `SKILL.md` files |
| `obra/superpowers` | 302,591 | MIT | 2026-10-20 | Methodology framework, 15 `SKILL.md` files |
| `anthropics/skills` | 182,494 | none declared | 2026-10-09 | Official skills, 20 `SKILL.md` files |
| `anthropics/claude-code` | 152,648 | none declared | 2026-10-20 | Harness; review ships as a **plugin command** |
| `awesome-skills/code-review-skill` | 2,126 | MIT | 2026-09-08 | One skill + 30 language references |
| `coderabbitai/skills` | 193 | MIT | 2026-10-20 | CodeRabbit's own skills |
| `alibaba/open-code-review` | 47,728 | Apache-2.0 | 2026-10-20 | A tool, not a `SKILL.md` skill |
| `openai/codex` (review-agent) | — | — | — | Sample asset inside the Codex source tree |

`alibaba/open-code-review` is deliberately excluded from the recommendation:
its README describes a "hybrid architecture code review tool: deterministic
pipelines + LLM Agent" — a service you run, not a skill an agent loads.

---

## 1. Best audit skill: `cloudflare/security-audit-skill`

<https://github.com/cloudflare/security-audit-skill> — 34,148 ★, 2,133 forks,
MIT, last push 2026-09-14.

The README states it seeded Cloudflare's vulnerability-discovery harness; the
repo is the single-repo starting point that harness grew from. The file list
backs the claim:

| File | Size | Role |
|---|---:|---|
| `skills/security-audit/SKILL.md` | 22,026 B | modes, safety rules, setup, planning |
| `RECONNAISSANCE.md` | 15,902 B | Phase 1: trust boundaries, coverage units |
| `HUNTING.md` | 22,446 B | Phase 2: hunter waves, coverage critics |
| `ATTACK-CLASSES.md` + 10 domain files | 7–16 KB each | memory safety, LLM, web/auth, client-side, supply chain, cloud, RPC, resource exhaustion, data isolation, desktop/mobile |
| `VALIDATION-AND-REPORTING.md` | 17,843 B | Phases 3–6 |
| `report-schema.json` | 14,494 B | JSON schema for `confirmed` / `needs_validation` / `rejected` |
| `validate-findings.cjs` + `.test.cjs` | 28,806 + 26,384 B | validator **with tests** |
| `validate-coverage-ledger.cjs` + `.test.cjs` | 33,522 + 28,483 B | ledger validator **with tests** |

Why it beats the alternatives on substance, not popularity:

- **Three verdicts, not two.** `confirmed` needs a complete source trace and a
  bounded observed result; `needs_validation` needs an exact unresolved fact and
  **no severity**; `rejected` records the disproved candidate. That is the same
  discipline this repo already applies to `ok` / `empty` / `failed`.
- **Adversarial validation is structural.** "The agent that checks a finding is
  never the agent that found it", restated per phase in `HUNTING.md` and
  `VALIDATION-AND-REPORTING.md`.
- **Severity requires impact** — likelihood × impact, not checklist deviation;
  defence-in-depth gaps are explicitly *not* vulnerabilities.
- **Anti-inflation:** "Multiple runs improve coverage… a single run found
  roughly half of the vulnerabilities that repeated runs found in total", and
  runs are additive via prior `coverage-ledger.json` / `findings.json`.
- **Agent-neutral.** It names roles (`parent`, `research`, `general`) and says
  to map them onto the platform's delegation mechanism, so it is not
  Claude-Code-only.
- **Guidance vs full audit modes.** Loading it does not authorise the six-phase
  workflow or file creation. Relevant here: this repo's `.gitignore` and
  `conductor/` rules make stray artifacts costly.

Caveats — real ones:

- **Heavy.** Full audit needs parallel sub-agents, Node for the validators, and
  an OS-enforced sandbox (no network, sanitised env, resource limits) for any
  target-controlled build or test. Without the sandbox the skill deliberately
  downgrades to `needs_validation` rather than executing code. On Windows, some
  of the write-isolation advice (`/tmp`, no-follow directory descriptors,
  POSIX race-safe APIs) needs an equivalent you can actually enforce.
- **Output lands outside the target** by default:
  `~/security-audit-skill/<repo-name>/run-<N>`. That is a feature (no dirty
  worktree) but it will not appear in this repo's `SCAN_REPORT_*` convention.
- **Security audit, not code review.** It hunts trust-boundary violations; it
  does not judge whether a diff matches its spec, which is what
  `ponytail-review` and `conductor` tracks already do here.

Install (as documented in its README):

```bash
npx skills add https://github.com/cloudflare/security-audit-skill --skill security-audit
```

Trigger surface: "security audit this codebase", "find security vulnerabilities
in ./src", "do a security review, output to …".

## 2. Best review skill: `trailofbits/skills` → `differential-review`

<https://github.com/trailofbits/skills> — 7,663 ★, 665 forks, CC-BY-SA-4.0,
last push 2026-10-20. 97 `SKILL.md` files across plugin directories.

`plugins/differential-review/skills/differential-review/SKILL.md` (225 lines)
plus `methodology.md`, `adversarial.md`, `reporting.md`, `patterns.md`, and a
`differential-review:adversarial-modeler` subagent.

Pipeline: Pre-Analysis → risk triage → code analysis → test coverage → blast
radius → deep context → adversarial → report.

What distinguishes it from a generic "review this diff" prompt:

- **Risk classification, not size.** Its rationalisation table pre-empts the
  obvious failure modes: "'Small PR, quick review' → Heartbleed was 2 lines",
  "'Git history takes too long' → history reveals regressions", "'Blast radius
  is obvious' → you'll miss transitive callers".
- **Quantitative blast radius** (caller counting) and an explicit **test
  coverage check on modified code** — both map directly onto this repo's
  `grep`-the-callers rule in `conductor/tool_use_rules.md`.
- **Git blame on removed security code**, with a red-flag list (removed
  validation, access-control modifiers removed, removed "security"/"CVE"/"fix"
  code) that escalates even in quick triage. Directly useful for this repo's
  history of subtle regressions (`_has_result` dead field, `AccessLevel` claims
  from dry runs, `logs_tail == []` vs `logs_status`).
- **Honesty clause:** "Be honest about coverage limitations", "Don't claim full
  analysis when time-limited", and a required report file rather than a chat
  summary.
- A quality checklist before delivery (all changed files analysed, line
  numbers + commits cited, report generated).

Caveats:

- **License is CC-BY-SA-4.0**, not MIT/Apache. Fine for internal use; the
  repo's own `LICENSE` should be read before redistribution or embedding.
- Examples lean smart-contract (reentrancy, `onlyOwner`), but the method is
  language-agnostic; the patterns file is where the bias shows.
- Requires a report artifact — a habit, not a defect, but it means it should
  write somewhere ignored (`.scratch/` is already in this repo).

Install:

```text
/plugin marketplace add trailofbits/skills
/plugin menu            # pick differential-review, rust-review, static-analysis…
```

Codex loads the same marketplace: `codex plugin marketplace add trailofbits/skills`.

### Same marketplace, worth pairing here

- `rust-review` — safe/unsafe boundary, memory safety, concurrency, panic-DoS,
  FFI, async; orchestrator + worker + dedup judge + false-positive judge, SARIF
  output, coverage verified against a parse of the source. Fits `dfs-core/`.
  Explicitly *not* for zeroization — that is `zeroize-audit`.
- `static-analysis` — CodeQL / Semgrep / SARIF parsing. Complements the
  existing `bandit` + `ruff` setup instead of duplicating it.
- `fp-check` — systematic false-positive verification with gate reviews; the
  missing half of most review skills.
- `supply-chain-risk-auditor` — version-matched advisories, abandoned
  upstreams, publisher concentration. Note its README says npm, PyPI and Go —
  **not Cargo**, so `deny.toml` stays the Rust gate.
- `second-opinion` — independent review from another harness for uncommitted
  changes, branch diffs, commits.
- `review-walkthrough` — interactive HTML walkthrough of a branch, explicitly
  opt-in (`disable-model-invocation: true`).

## 3. Official options: thinner than their star counts suggest

**`anthropics/skills` (182,494 ★) has no review or audit skill.** Its tree
contains 20 `SKILL.md` files; none matched `review|audit|verif|secur|quality`.
The official review surface lives elsewhere.

**`anthropics/claude-code` → `plugins/code-review/commands/code-review.md`**
(7,297 B) is a PR command, not a skill:

- Step 1 skips closed/draft/already-reviewed PRs;
- loads `CLAUDE.md` files scoped to the changed paths;
- runs **4 parallel reviewers** (2 × CLAUDE.md compliance on Sonnet, 2 × bug
  agents on Opus) with an explicit high-signal-only bar — syntax/type failures,
  definite wrong results, quotable rule violations; **no style, no input-
  dependent speculation, no "improvements"**;
- then a **validation subagent per issue** before anything is reported.

Excellent false-positive discipline, but it is welded to `gh` CLI and GitHub
PRs, so it does not help with this repo until it has a remote. `AGENTS.md`
notes: "no remote configured".

**`openai/codex` → `codex-rs/skills/src/assets/samples/review-agent/SKILL.md`**
(57 lines) is the best short review contract found:

- read `AGENTS.md` first;
- inspect the complete diff plus surrounding code for each changed path;
- keep going after the first finding;
- resolve the comparison ref via `git merge-base HEAD <ref>` — compare what
  would merge, not the branch tip;
- flag only issues that are meaningful, discrete, actionable **and introduced
  by the change**;
- never modify files, commit, push or post comments.

It is a bundled sample asset inside the Codex source tree, not a marketplace
skill — copy the 57 lines into `.agents/skills/` if a minimal read-only reviewer
is wanted.

## 4. `obra/superpowers` — most-adopted, least review depth

<https://github.com/obra/superpowers> — 302,591 ★, MIT, pushed 2026-10-20,
15 `SKILL.md` files.

The review pair is `skills/requesting-code-review/SKILL.md` (95 lines) +
`code-reviewer.md` (6,449 B reviewer prompt) and
`skills/verification-before-completion/SKILL.md` (120 lines).

Its value is workflow, not analysis:

- "Review early, review often", mandatory after each task, before merge.
- The reviewer prompt adds a genuinely good clause: *spec silence is not
  permission* — judge unstated behaviour by what a reasonable user expects, and
  **list everything you declined to judge**, one line each, so nothing is
  dropped silently.
- `verification-before-completion` is the strongest anti-lying rule set found:
  "NO COMPLETION CLAIMS WITHOUT FRESH VERIFICATION EVIDENCE", with a
  claim → required-evidence table and "skip any step = lying, not verifying".

But `requesting-code-review` itself has no git-history analysis, no blast
radius, no coverage check, no severity rubric. Adopt the verification skill;
take review method from Trail of Bits.

Install: `/plugin install superpowers@claude-plugins-official`.

## 5. `awesome-skills/code-review-skill` — breadth for this stack

<https://github.com/awesome-skills/code-review-skill> — 2,126 ★, MIT,
pushed 2026-09-08. `SKILL.md` is 11,820 B; the substance is in `reference/`:

`python.md` 24,595 B · `django.md` 28,935 B · `fastapi.md` 26,554 B ·
`qt.md` 21,483 B · `rust.md` 21,471 B · `c.md` 20,102 B ·
`security-review-guide.md` 13,247 B · `architecture-review-guide.md` 18,437 B ·
`performance-review-guide.md` 19,616 B · `cross-cutting/` (async, error
handling, N+1, SQLi, XSS).

No process, coverage accounting or verification gates — it is a large checklist
library. Useful as reference material behind `ponytail-review`; not a
replacement for it.

## 6. Rejected / marginal

- `coderabbitai/skills` (193 ★, MIT) — correct license and fresh, but small and
  vendor-tied to CodeRabbit's hosted review.
- `akkie76/code-review-skills` (84 ★) — "evidence-based" framing is right, but
  a single-maintainer repo with no verification tooling.
- `openqodex/openqodex` (777 ★), `coldteadotai/pr-lens` (2,157 ★),
  `hyhmrright/brooks-lint` (1,540 ★) — products/visualisers around review, not
  `SKILL.md` workflows.
- `Imbad0202/academic-research-skills` (53,174 ★) — top hit for "review" but it
  is literature review, not code.
- `rebelytics/one-skill-to-rule-them-all` (3,468 ★) — meta-skill for writing
  skills; adjacent, not a review skill.

---

## Overlap with what is already here

| Existing | Lines | Adds over the external options |
|---|---:|---|
| `.agents/skills/ponytail-review` | 101 | Plain-English findings, reads callers/tests not just the diff, calm about over-engineering |
| `.agents/skills/ponytail-audit` | 104 | Whole-repo ranking (correct → safe → load → tested → fast → lean) |
| `.agents/skills/project-xray-deep-scan-triscale-audit` | 309 | Produces `SCAN_REPORT_<PROJECT>_<YYYYMMDD>.md` in the repo root, three critique passes, conductor bridge |

What the GitHub picks add that these do not: **machine-checkable output**
(Cloudflare's schema + validators), **git-history differential analysis and
blast radius** (Trail of Bits), **Rust/C static analysis with SARIF**
(static-analysis, rust-review), and **independent false-positive verification**
(fp-check, Cloudflare Phase 5).

Suggested division for this repo:

1. `ponytail-review` on every change (cheap, already installed).
2. `differential-review` for changes touching `dfs/core/`, `dfs/modules/`
   evidence paths, or `dfs-core/src/`.
3. `security-audit` in `deep`/`standard` profile before a release, output
   outside the repo, findings turned into conductor tracks.
4. `rust-review` for `dfs-core/` before touching the `#[pyfunction]` contract.

---

## Installed state (2026-10-21)

All three skills were installed with the Skills CLI into the repo's existing
local skill dir. `.gitignore` lines 79 and 81 ignore `.agents/` and `.claude/`
(verified with `git check-ignore -v`), so the installs are local-only and the
only tracked change from this survey is this document.

```bash
# .agents/skills/security-audit            20 files (validators + schema + tests included)
npx skills add https://github.com/cloudflare/security-audit-skill \
  --skill security-audit --agent universal --yes --copy

# .agents/skills/differential-review        7 files (SKILL + 4 references + assets)
# .agents/skills/rust-review                1 file  (SKILL.md only — see below)
npx skills add https://github.com/trailofbits/skills \
  --skill differential-review --skill rust-review --agent universal --yes --copy
```

Use `--agent universal` for `.agents/skills`. **Do not use `--agent '*'`**: it
wrote the same skill into 48 other agent directories (`.adal`, `.windsurf`,
`.zencoder`, …) in the repo root, none of them gitignored. Those were removed;
`skills-lock.json` and a root-level `skills/` copy created by the first attempt
were removed as well.

### What was verified

| Check | Result |
|---|---|
| `node --version` | `v24.14.1` |
| `node .agents/skills/security-audit/validate-coverage-ledger.test.cjs` | **24 pass, 0 fail, 7 skipped, exit 0** |
| `node .agents/skills/security-audit/validate-findings.test.cjs` | **22 pass, 7 fail, 5 skipped, exit 1** |
| `node .agents/skills/security-audit/validate-findings.cjs <any-file>` | fails before reading: `Failed to read findings JSON: OS no-follow and nonblocking input protection is unavailable` |

All seven failures are the same Windows limitation, in `readFileWithinLimit`
(`validate-findings.cjs:604-609`):

```js
const noFollow = fs.constants.O_NOFOLLOW;   // 0 on Windows
const nonBlock = fs.constants.O_NONBLOCK;   // 0 on Windows
if (!Number.isInteger(noFollow) || noFollow === 0 || ...) {
  throw new SafeInputError("OS no-follow and nonblocking input protection is unavailable");
}
```

That reader is the CLI's only input path (the single call site is line 719, no
stdin route), so `findings.json` cannot be schema-validated on native Windows.
There is no environment-variable escape hatch (`grep process.env` → none).

Consequences for using it here:

- Phases 1–3 (reconnaissance, hunting, candidate validation) run normally, and
  `coverage-ledger.json` is validated on Windows.
- Phase 4 onward cannot mark anything `confirmed`; the skill's own rule then
  keeps findings at `needs_validation`. Exit codes will be non-zero.
- The ways out are a Linux environment (WSL Debian/Kali and Docker Desktop are
  listed by `wsl -l -q` on this machine) or GPU-free `node:24` container.
  **Neither was exercised** — `wsl -e node --version` timed out after 90 s and
  was abandoned, so treat the workaround as untested.

### `rust-review` installed incompletely

The CLI copies only `plugins/rust-review/skills/rust-review/SKILL.md` (406
lines); the plugin's `scripts/`, `prompts/clusters/`, and subagent definitions
are in sibling directories it does not copy. The skill itself says this is
fatal: resolve `${RUST_REVIEW_PLUGIN_ROOT}` or "**abort** with a message naming
the roots searched". Its workers and judges are also registered plugin
subagents (`rust-review:rust-review-worker`, `-dedup-judge`, `-fp-judge`) that a
plain skill install does not provide.

So the installed copy is a Rust security checklist, not the orchestrated
workflow. To get the real thing:

```text
/plugin marketplace add trailofbits/skills     # Claude Code / Codex
/plugin menu                                   # rust-review, differential-review, static-analysis…
```

`differential-review` has the same shape but degrades better: its four
reference documents (`methodology.md`, `adversarial.md`, `patterns.md`,
`reporting.md`) *are* copied, and the missing
`differential-review:adversarial-modeler` is offered by the SKILL as an
optional delegation ("or delegate to…"), not a prerequisite.

## Method & limitations

- Star/fork/license/`pushed_at` values come from
  `GET https://api.github.com/repos/<owner>/<repo>`; file sizes from
  `GET /repos/<owner>/<repo>/git/trees/<branch>?recursive=1`; quoted text from
  the raw `SKILL.md` / `README.md` at the default branch.
- **Installed but not run end-to-end:** the three skills are installed (see
  "Installed state"), and the Cloudflare validators were executed under Node.
  No actual audit or review was performed on this codebase with them, so every
  quality judgement above is about the instruction text and its tooling, not
  about observed findings. GitHub code search
  (`/search/code`) requires authentication and returned 401, so the survey is
  limited to repositories findable through `/search/repositories`, topic
  listings and web search — a skill that is buried in a monorepo with an
  unremarkable README may be missing.
- Star counts are a popularity signal that this survey deliberately does not
  treat as quality: `obra/superpowers` has ~9× Cloudflare's stars and a far
  thinner review skill.
