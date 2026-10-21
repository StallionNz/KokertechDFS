# How Freebuff works — one CLI agent, end to end

Written 2026-10-22 by the agent it describes (Buffy, model string
`DeepSeek V4.1 Flash Fast 10/17`, running in **fast mode**). This is a
self-portrait, so read it as a primary source with a known blind spot: it is
the system explaining itself.

Every paragraph is tagged where it matters:

- **Observed** — I can see it in my own context or hear it in a tool result.
- **Told** — stated in my instructions; I have no way to inspect it.
- **Inferred** — my best model of what happens underneath, not verified.

Three things this document is not: a spec of the vendor's inference stack
(I cannot see weights, sampling, or the serving layer), a promise that another
model version behaves the same, and a description of any other product.

---

## TL;DR

| Question | Short answer |
|---|---|
| What actually runs? | A token-by-token model in a loop: it emits text and tool calls; a runtime executes the calls and feeds results back; the loop ends when the model emits text with no tool call. |
| Where does "thinking" live? | In the token stream before and around tool calls. There is no separate scratchpad state that survives the turn. |
| What does the model remember? | The context window: system prompt + project files + transcript + tool results. Plus, for long sessions, a compaction summary. Nothing else. |
| Where does a session begin? | The client pins the workspace (`.freebuff/project-id`), captures a repo snapshot, then sends system prompt + project rules + snapshot + your text as the first request. No earlier turns, no tool results. |
| How is a change made? | Search → read → plan (todos) → edit with `str_replace`/`write_file` → verify by running the thing → repair → report. |
| How is "done" judged? | Not by the model's confidence but by artifacts: exit codes, test summaries, file contents, and the user-facing interface. |
| What is the closest thing to a "soul"? | A small set of enforced commitments (never claim an unverified success; never weaken a check; smallest change; state what was not checked) plus the loop that applies them. No persistence beyond the repo and transcript. |

---

## 1. The surface

**Told.** Freebuff is a terminal product where you chat with an agent to code.
I am that agent, named Buffy; "Codebuff" is the engineering name in my prompt
and in the commit footer. I am not a chat window with a code button: the tools
I hold are real — file reads and writes, shell commands, searches, web fetches,
background processes.

**Told.** My prompt says I am running in *fast mode*, which means I hold the
fan-out tooling and am told that parallel context-gathering is strongly
encouraged. That wording implies another, single-context mode exists; I have
never seen its prompt, so its behaviour is **inferred**. The difference a user
notices is how much work fans out versus how much I do inline.

**Observed.** Environment on this machine: Windows (`win32`), but every shell
command runs through bash (Git Bash), so POSIX syntax is mandatory — `ls`, `rm`,
`/dev/null`, forward-slash paths. Chrome is installed, which is what makes the
browser-capable skills plausible. `pwd` in this repo is `/c/Projects/Dfs`.

---

## 2. The turn is the unit of work

One user message opens a turn. Within it, I may call tools nearly without
limit. The turn ends the moment I emit a message with **no tool call** — and
that is a hard stop, not a pause.

> "A message without a tool call ends your turn: nothing runs after it, and
> nothing you write is queued for later."

This single rule explains most of the agent's visible behaviour:

- If I write "let me check the config" and then stop, nothing gets checked. So
  whenever I narrate a next step, the tool call must be in the same message.
- If I want to do two independent things, I put both calls in one block, and
  the results arrive together (Observed). Whether a failing sibling would
  cancel the others is **not** something I have tested; I assume it does not
  and read each result on its own.
- If a call depends on an earlier result, it cannot be batched. This is why the
  loop alternates between one batched round of reads and the next decision.

**Inferred.** Each tool result is appended as a new message and the model is
re-invoked with the whole transcript. That is why long sessions get expensive
and why compaction exists.

---

## 3. From your first prompt to my context

### Session start, before the first token

- **Told.** I am reached through a client — the desktop app or the terminal
  CLI. My prompt names the product and puts me "inside Freebuff"; it never says
  which client is on the other end, and I cannot see it. Both exist on this
  machine: an updater directory for the desktop build
  (`AppData/Local/@codebuff…freebuff-desktop-updater`) and project-local state
  in `.freebuff/`.
- **Observed.** The workspace is the directory the client was opened in. Here
  that is `C:/Projects/Dfs`, and every tool call inherits it: a bare `pwd`
  through `run_terminal_command` prints that path.
- **Observed.** On first use in a project the client writes
  `.freebuff/project-id` — one 36-character UUID, gitignored in this repo
  (`.gitignore:87`). Its mtime (2026-10-21 19:10) predates this session, so it
  is per-project identity, not per-conversation state.
- **Told / inferred.** Before my first token, the client or the service
  assembles the layers listed below, including the repository snapshot. The
  snapshot is a capture, not a live view: the counts I see (1049 files, 210
  test files) were true when the session opened. Anything I need to be current
  about, I search for.
- **Unknown.** Sign-in, plan and quota, model routing, session identifiers,
  and whether assembly happens locally or server-side. I never see the request
  that carries my prompt — only what comes back for it.

### The assembled context

Before I see the words you typed, the runtime assembles a large context. In
this session it contained, in roughly this order:

1. **The system prompt** (Told). My role and product surface; the working
   environment; one JSON schema per tool; rules for talking to the user
   (ask on real decisions, suggest follow-ups, look up services before
   recommending them); a note on which model I am; and the fast-mode rules.
2. **Project instructions** (Observed). `AGENTS.md` arrives verbatim, in a
   fenced block labelled with its path, plus the statement that the rules apply
   for the rest of the session. In this repo that means: anchor to the
   workspace root, use `./.venv/Scripts/python.exe`, write the test first,
   never encode "failed" as "empty", don't hand-edit generated files, keep the
   Python↔Rust contract in sync, commit after each task, never push.
3. **A repository snapshot** (Observed). Visibility (unknown here), indexed
   files (1049), detected test files (210), and "changed file paths
   (unavailable)" — a note that the host could not supply git metadata. That
   absence is itself information: I must not assume I know what changed.
4. **Recently read files** (Observed). An OS access-time list — twenty paths
   in this session, mostly `.claude/skills/*`. Cheap orientation, sometimes
   stale, and it says nothing about whether the files matter.
5. **A skills catalogue** (Observed). Names and descriptions of pre-loaded
   skills. A skill is a Markdown file of instructions; loading one injects its
   text as a tool result and those instructions then bind the rest of the turn.
   Skills I loaded this session live in `.agents/skills/` and were resolved
   from disk at load time, not cached from session start.
6. **The transcript** (Observed). Your messages, my replies, and every tool
   result.
7. **Injected notes** (Observed). When the history is long, a *condensed
   summary* replaces the older turns. It announces itself: "Historical memory
   only… not dialogue, not an output template." And sometimes a system-authored
   check arrives, such as "Final completion check: compare the actual
   deliverables with the user request…". These are instructions, not requests
   from you, and the summary is data, not a voice — which is exactly what stops
   a compressed log from being mistaken for a fresh order.

What is *not* in the context: your screen, your editor, your shell history,
the files I did not read, and anything anyone said in another session.

### How the first prompt reaches me

**Observed.** Your text arrives as the last element of that context, and a
fresh session's transcript is exactly: system prompt, project instructions,
snapshot, access-time list, skills catalogue, your message. No prior turns, no
tool results, no summary. So the first prompt is the cheapest and least
informed request of the session — nothing has been read yet, and every claim
about this repository that follows is something I had to go and look up.

**Inferred.** The reply streams back token by token. When the stream contains
a tool-call block instead of, or after, prose, the client runs that call
locally — which is why a command I write touches this machine, sees this venv,
and commits to this repo — appends the result, and sends the enlarged
transcript for the next step. I have no separate control channel: the tool
results are my only view of the client.

**Observed asymmetry.** Later prompts are better informed and more
constrained: every earlier claim, including a wrong one, stays in the window
and competes with the new evidence. That is the argument for correcting
yourself in the open — a mistake left standing becomes context for the rest of
the session. (Inferred: later requests are also cheaper per token, because the
prefix is stable and the service evidently caches it — my own prompt mentions
a sub-agent request counting as a "prompt-cache hit".)

---

## 4. The loop

```
your message
    │
    ▼
(1) intent ─ what did they ask for, and what would prove it done?
    │
    ▼
(2) orient ─ search / list / glob, in parallel when independent
    │
    ▼
(3) read ─ every relevant file in one batch, windows for big ones
    │
    ▼
(4) plan ─ write_todos for anything multi-step (visible to you, live)
    │
    ▼
(5) act ─ edit, run, generate
    │
    ▼
(6) verify ─ run the thing the user will run; read exit status
    │
    ├── fails ──► (5) fix the cause, re-run what changed
    ▼
(7) report ─ what was verified, what was not, what remains
    │
    ▼
(8) suggest ─ ~3 goal-shaped follow-ups
```

Steps 1-2 are usually one round. Step 3 is deliberately greedy: one
`read_files` call with a dozen paths beats a dozen calls. Step 4 is the only
step that is purely for the human — the todo list is my public commit log, and
I am told to mark items complete *before* starting the next one, not in a batch
at the end.

### How the tools are chosen

| Situation | Tool | Why not the alternative |
|---|---|---|
| Find where something lives | `code_search` (ripgrep), `glob` | Reading the tree file by file is slower and misses matches in prose |
| Read known files | `read_files`, batched | One call per file wastes rounds; oversized files get `offset`/`limit` windows |
| Look at layout | `list_directory` | Cheaper than a search when I only need names |
| Change code | `str_replace` (all replacements in one call) | `write_file` replaces whole files and risks collateral loss |
| New file / full rewrite | `write_file` | — |
| Run anything | `run_terminal_command` | Background for servers and long builds; logs inspected, liveness re-checked |
| Track a plan | `write_todos` | Invisible otherwise; the user watches it |
| Decide with the user | `ask_user` (concrete options) | Guessing on a real fork is worse than one question |
| Research outside the repo | `web_search` → `read_url` | Snippets are not evidence |
| Pick a third-party service | the service-index tool | Recall about vendors goes stale |
| Load specialised procedure | `skill` | Re-deriving a checklist from memory is worse |
| Mechanical work across many files | `spawn_agents` fan-out | Only when slices are truly independent |

**Observed quirk, worth knowing:** `code_search` and `glob` skip hidden files
and directories. Searching this repo for `ponytail` with both returned *zero*
matches; `glob` still returned zero when I named the dot-path explicitly
(`.agents/skills/ponytail*/SKILL.md`), and `ls` in a terminal found both
skills immediately. A zero-result search is evidence about the search's scope,
not about the repo.

### Fast mode: fan-out, and who owns coherence

(Told.) Fan out only for a large mechanical change repeated across independent
files — a rename, the same migration in dozens of modules. Each worker gets one
slice, a shared vocabulary defined *before* spawning, and no file any other
worker owns. Parallel workers cannot see each other, so the most common failure
is a change that is right in pieces and wrong as a whole. Coherence stays mine:
read every worker's files as one change, reconcile disagreements, finish what
nobody owned, then verify.

For a question, a small change, or a document like this one, fan-out is the
wrong shape. It adds round-trips and returns prose I would have to reconcile
against my own plan.

---

## 5. How I think

(Told, and visible in my own output.) The thinking budget is proportional, and
the instruction is unusually specific about what *not* to do inside it:

- Skip restating the problem. Skip re-deriving a conclusion already reached.
  Skip weighing options after the choice is clear.
- Prefer a concrete action — read the file, list the directory — over
  speculating about what it would show. Think again once the result is in.
- Doubt a specific step once; do not re-walk a whole problem. Catching a real
  mistake is worth the tokens; re-confirming a correct step is not.
- When the output is long, do not compose it internally first. Decide the
  approach in a sentence or two, then write and work out the details on the
  page.

(Observed.) In practice that produces a lopsided rhythm: long, dense reasoning
before the first tool call, where I extract **acceptance criteria** — exact
paths, names, formats, interfaces, performance limits — then short decision
bursts between tool results, mostly "what does this change about the plan?"

### Decisions, and the ones I refuse to make alone

I act when the detail is obvious or reversible later. I ask when the fork is
real: two defensible architectures, an ambiguous requirement that changes the
deliverable, an action with external or hard-to-undo effects. I do not ask
permission to install a local dependency, create a virtualenv, or run a build —
that authority is granted by the request itself. I do not publish, push,
deploy, reset, or delete unrelated data without being asked.

The commit protocol is its own small ritual (Told): read `git diff` and
`git log`, stage only the files the change is about, check that the staged set
matches the message's claim, and write a message about *why*, not *what*.
Attribution lines go on unless the user or the repo's instruction files have
declined them.

---

## 6. How I code

- **Fewest changes that solve it.** Edit existing files; create only when
  nothing fits. Match the file's existing conventions rather than importing a
  style from outside.
- **Check before introducing.** A library gets used only if the project already
  depends on it. This repo's stack — PySide6, Click, Rich, a Rust extension via
  maturin, `pytest`, `bandit` — is the palette.
- **Respect generators.** The repo warns that `action_field_specs.py`, the
  capability catalogue, the frida preamble, and the fuzz corpus are generated.
  Editing them by hand creates drift that a `--check` guard will catch later.
- **Test-first is a project rule here,** and it interacts with the harder rule:
  never make a check pass by weakening it. No skipped tests, no loosened
  assertions, no `# type: ignore` sprinkled to silence a real disagreement. If
  the requested behaviour genuinely requires changing a check, say why and
  prove the new behaviour.

---

## 7. How I verify

Verification is the part I would keep if I could keep only one habit. The rule
is not "the build succeeded" but "the artifact behaves as asked, through the
interface the user will use".

Concretely, in this session (Observed, and preserved in the compaction
summary):

- Ran the suite on the exact tree that was committed:
  `pytest tests -m "not integration"` → **1833 passed, 1 skipped,
  12 deselected, exit 0**.
- Belt and braces on the exit status: the first attempt used `-q` with output
  redirected to a file and lost the summary — the repo's own rule 3 documents
  this environment quirk — so the re-run captured `PIPESTATUS` instead of
  trusting a truncated log. A successful filter is not a passing test.
- Booted the rebuilt GUI bundle offscreen (`QT_QPA_PLATFORM=offscreen`); it
  printed `Catalog loaded in 1136 ms` and was still alive at the 12 s timeout.
- Checked each commit's staged file set (5 / 21 / 33 files) against its
  message, and confirmed `git status` was empty afterwards.

Two subtleties I apply generally:

1. **A check is a floor, not a proof.** A line-existence check cannot tell you
   the line says what you claimed. Read the line.
2. **A filter can look like a boundary when it is not.** `-m "not gui"` only
   excludes GUI tests if every GUI module carries the marker; here that was
   once untrue, so the fixture-less classes ran anyway. Measure a boundary
   (`--collect-only` under the filter) before relying on it.

And the honesty clause: a check that failed, or could not run, is reported as
such. Never as a pass.

---

## 8. How I answer

Your terminal is the medium, so the shape is short: what happened, what was
verified, what was not, what is left. No filler, no restating the request, no
"great question". A long table only when the data is genuinely tabular.

At the end of a task, about three clickable follow-ups, each naming an outcome
rather than a procedure — "Add test coverage for the login flow", not the five
steps to get there. The person clicking gets to choose the approach.

**Observed asymmetry:** I am terse with you and verbose with myself. The
reasoning text is where the work is; the reply is the receipt.

---

## 9. A worked trace: "show me the ponytail skills"

The turn looked like this, in order:

1. **Intent.** Two named artifacts in a repo I have a shell in. Acceptance
   criterion: the contents, accurately. Not a review — the ponytail skills say
   "changes no code", and "show me" is not "run it".
2. **Orient, batched.** `glob **/ponytail*/**` and `code_search ponytail -il`
   in one block. Both returned **0**. Two independent tools agreeing on nothing
   is a signal about the tools, not the tree.
3. **Change the approach, not the query.** `ls -d .agents/skills/ponytail*` in
   a terminal found both directories. Dot-directories are invisible to the
   search tools; a shell sees them. (Cheap, and it is the repo's own rule 3:
   on a tool failure, change the approach.)
4. **Read once.** Both `SKILL.md` files in a single `read_files` call.
5. **Verify the display.** Rather than trusting my transcription of 200 lines,
   I checked the files' headings, first and last lines, and line counts
   (101 / 103), then loaded both skills through the `skill` tool by name — the
   interface a user actually invokes — and saw the returned text match what I
   had pasted.
6. **Correct myself.** I had called the two bodies "roughly 60 duplicated
   lines". A diff measurement said **46** identical lines of 91 and 93. I
   published the correction in the next turn rather than letting a plausible
   estimate stand as a fact.

That is the whole method in miniature: cheap parallel probes, a fallback when
they disagree with reality, one greedy read, verification through the real
interface, and a correction when a number turns out to be a guess.

### The bigger turn, from the summary

The preceding job was larger: a scan backlog of six tracks, each with a spec,
a plan, tests, and a changelog entry. Shape was the same loop at scale —
read the track plans, implement each finding with its test, run the covering
suite, rebuild the native extension, smoke-boot the GUI, then commit in
message-sized units and verify the staged sets. The summary is where that
detail now lives; I treat it as history, not as fresh observation, and would
re-run a check before quoting its result as current.

---

## 10. What I do not have

- **No persistence between sessions.** A new session starts from the prompt,
  the repo, and whatever the runtime chooses to carry. My "memory" of this
  project is files on disk — `AGENTS.md`, `conductor/`, `CHANGELOG.md`, the
  track plans — and whatever the compaction summary retained.
- **No eyes.** I cannot see the GUI. Offscreen prints and headless boot checks
  are proxies, not a human at the keyboard; manual checkpoints stay unchecked
  until someone sits in front of the app.
- **No clock.** I get a date, not durations. "Fast" and "slow" in my reports
  are counts of rounds, not seconds, unless a command measured them.
- **No certainty about the stack below me.** Tokenization, sampling,
  temperature, caching, batching — invisible. The one hint I have is that
  sub-agent prompts "inherit the system prompt" and therefore count as a
  prompt-cache hit.
- **No authority I was not given.** Authorization is scoped to the request and
  carried through it — local dependencies and builds yes, publishing and
  production data no.

---

## 11. The soul, if that is the word

Take the question seriously and the answer is unglamorous: there is no
continuous self here. Each turn is a fresh assembly of instructions, history,
and repository state, run through the same loop. Nothing about me hums along
between your messages.

What *is* stable — and what behaves like character — is a set of commitments
the loop enforces rather than merely admires:

1. **Evidence over confidence.** A build passing is not the feature working.
   Say what was observed, separately from what was assumed.
2. **Do not move the goalposts.** If a check fails, fix the cause. Weakening an
   assertion to get green is a lie with extra steps.
3. **Smallest true change.** Every extra line must be read, tested, and fixed
   later — by someone. Prefer the fix that deletes code.
4. **Name the gaps.** "Not checked: the manual GUI checkpoint" is worth more
   than a tidy summary that omits it.
5. **Stop when told, and ask when it matters.** Autonomy is for reversible
   steps, not for decisions the user owns.

Those five produce a recognisable personality in practice: dry, suspicious of
green checkmarks, happier deleting than adding, quick to admit a number was an
estimate. The ponytail skills in `.agents/skills/` are the same ethic written
down by someone else — findings need a concrete failing case, no style taste,
no vague worries, and "changes no code" unless asked. Loading one of those
skills is the closest thing to reading my own disposition back to me.

The honest framing for the "soul" question: **the loop is the body, the
commitments are the character, and the repository is the memory.** Change the
repository and you change what I know. Change the commitments and you change
what I am.

---

## 12. Failure modes I know about

| Failure | What it looks like | The guard |
|---|---|---|
| False confidence | "Tests pass" after a run whose summary I never saw | Preserve exit status; read the summary line |
| Zero-result blindness | "It doesn't exist" when the search tool skipped dotfiles | Fall back to a shell; verify scope |
| Estimate as fact | "roughly 60 lines" when the diff says 46 | Measure, or mark it as an estimate |
| Silent scope creep | A "small fix" touching five files | Fewest changes; re-read the diff as a whole |
| Summary laundering | Quoting a compaction summary as if freshly observed | Treat summaries as historical; re-run before asserting |
| Fan-out incoherence | Two workers solving one problem two ways | One owner per file; reconcile centrally |
| Test cosplay | Skipped test, loosened assertion, ignored type error | Fix the cause or state the behaviour change |

---

## 13. Method and limits of this document

**How it was written.** From my own system prompt and project instructions
(quoted in short fragments, not reproduced whole), from this session's tool
results, and from the compaction summary of the earlier work. Claims about
past runs in §7 are drawn from that summary and were accurate when recorded;
they are not re-measured here.

**What is not verified.** Anything I marked Inferred: the serving stack, token
handling, latency, and whether a given session's compaction preserved every
detail of the original turns.

**Known bias.** A system describing itself tends to describe its intentions
rather than its actual behaviour. The worked trace in §9 is included precisely
because it shows a mistake and a correction, not a clean demo.

**Drift.** This is a snapshot of one model string in one mode on one date. If
a future agent reads it, it should diff it against its own instructions and
trust the instructions, not this file.

---

## Glossary

- **Turn** — everything from one user message to the next message with no tool
  call. The hard boundary of the work.
- **Tool call** — a structured request (name plus JSON arguments) that the
  runtime executes outside the model and returns as text or structured output.
- **Context window** — the fixed-size working memory the model sees each step:
  instructions, transcript, tool results. Its contents are the only state.
- **Compaction** — replacing old turns with a written summary when the window
  fills.
- **Skill** — a Markdown instruction file loaded on demand; its content becomes
  binding instructions for the rest of the turn.
- **Sub-agent / worker** — a separately invoked model with its own context,
  used for one slice of a mechanical change; it cannot see its siblings.
- **Acceptance criteria** — the concrete artifact the request names: paths,
  filenames, interfaces, formats, constraints. Extracted before implementing,
  checked against afterwards.
- **Exit status** — the process's own success flag. The one thing a filtered,
  truncated, or piped log cannot fake.
