# Tool Use Rules (learned from real failures)

A distilled rulebook from actual tool failures observed in this project. Every
entry records a **real failure**, its root cause, and the **correct approach**.
When a tool call fails, do not blindly retry it — change the approach.

---

## 1. Complex shell commands with escaping and nesting

**Symptom.** Command failures, mangled quoting, or truncated output when a
command has nested quotes, backslashes or grep alternations inside a double-quoted
string.

**Root cause.** Inline command strings get mangled across tool serialisation
layers; bash on Windows also treats `\` as an escape in Windows paths.

**Correct approach.**
- Keep commands short and simple; prefer single quotes for the outer shell string.
- Use forward slashes for paths (`/c/Projects/Dfs`, not `C:\Projects\Dfs`).
- For anything with alternation or multiple steps, write a temp script and run it.

---

## 2. Anchor file operations to the workspace root

**Symptom.** A scan or listing probes a parent or external drive root instead of
this project.

**Root cause.** Ambiguous root assumption. Probing outside the workspace can
surface unrelated files and hit permission boundaries.

**Correct approach.** Anchor every scan, listing, search and test invocation to
`C:/Projects/Dfs` (or the `d`-root you were explicitly given). Never probe
external roots unless the user names them.

---

## 3. `pytest -q` output is lost when redirected to a file

**Symptom.** Redirecting the suite to a log file (`... -q > out.txt`) on this
machine exits `127` after printing progress dots, with no summary line. No test
result is captured in the file.

**Root cause.** An environment artefact of the quiet reporter under redirection
on this workstation — not a project defect.

**Correct approach.** Capture with `-v` (and `--tb=no -p no:cacheprovider` for
volume): `./.venv/Scripts/python.exe -m pytest -v --tb=no > log.txt`. If you must
run `-q`, do not redirect; read the summary from stdout. When piping, capture the
exit status explicitly (`set -o pipefail` or check `$?`) so a successful filter is
never mistaken for a passing test.

---

## 4. A marker filter is only a boundary if every test carries the marker

**Symptom (historical).** The documented `-m "not gui"` deselect still ran (and
failed) GUI tests, making it look like the docs gap was invisible to CI.

**Root cause.** The `gui` marker was applied per-test in most of `tests/gui/`,
but the classes in `tests/gui/test_launch.py` and `tests/gui/test_onboarding.py`
carried **no marker**, so the marker expression could not exclude them.

**Status: closed 2026-10-20.** Every module in `tests/gui/` now carries a
top-level `pytestmark = pytest.mark.gui`, and
`pytest tests/gui -m "not gui" --collect-only` collects nothing (exit 5), so the
command in `workflow.md` is a real boundary.

**Rule that survives.** Never assume a marker filter is a boundary — measure it
(`--collect-only` under the filter) before relying on it. Name files explicitly
when isolating GUI behaviour, and give a new test module the marker in the same
commit that adds it.

---

## 5. A line-existence check is not a content check

**Symptom.** A citation/verification script reports "all citations resolve"
while three of the referenced lines say something different from the claim.

**Root cause.** The checker confirms a file has that many lines. It cannot
confirm the line contains what you said it does.

**Correct approach.** After any automated check passes, read the specific line for
any claim that matters. Treat the automated check as a floor, not a proof.

---

## 6. Do not edit generated artefacts by hand

**Symptom.** A generated Python catalogue or compiled JS bundle drifts from its
source of truth.

**Root cause.** `dfs_headless_cli/action_field_specs.py` is generated from the
TUI action catalogue (`dfs-tui/src/app/catalog/`), and
`dfs/modules/runtime/_bridge/java-bridge-preamble.js` is a frida-compiled bundle.
Both are committed. There is no in-tree generator for the bundle.

**Correct approach.** Change the source of truth and regenerate; never hand-edit
the generated file. If no generator exists (the JS bridge today), record the
exact upstream version and build recipe beside the file rather than editing it.

---

## 7. Match errors precisely; never assert on live external state

**Symptom.** Flaky or meaningless assertions from broad bare-substring error
matching, or tests that assume a device/tool is present.

**Correct approach.**
- Match by exception type or a precise phrase, not a broad substring.
- Any test needing ADB, a device, a BLE/WiFi radio or Frida must **skip** when
  the dependency is absent — never assert on live hardware state.
- Rust changes cannot be verified with `cargo test` unless the Rust toolchain is
  actually installed; say "not run" rather than implying it passed.

---

## 8. A hand-written track registry loses entries when it is edited twice

**Symptom.** Scaffolding several tracks in one session leaves a track registered
nowhere in `conductor/tracks.md`, though its directory, `spec.md`, `plan.md` and
`metadata.json` were created correctly — so the track is invisible to the next
session that reads the registry.

**Root cause.** The registry is a Markdown table maintained by hand. It used to
be written by a `scaffold_track.py` helper, and the first version of this rule
described that helper's bug: `register_in_tracks_md()` split the file on
`## Active Tracks`, then on the *first* `---`, and rebuilt it, so a second run
discarded the entry the first run had added. **That script is no longer in the
tree** (rewritten 2026-10-25); the same failure now comes from editing the table
by hand in several passes, where the second edit rewrites the section from a
copy that predates the first.

**Correct approach.** A track is a directory `conductor/tracks/<slug>_<date>/`
holding `metadata.json`, `spec.md` and `plan.md`. After creating any, check every
directory has its row — do not trust the edit you just made:

```bash
./.venv/Scripts/python.exe scripts/check_track_registry.py
```

It reads the row's link — `tracks/<slug>/` — not the bare slug, so a track named
in a paragraph does not count as registered, and it reports both halves: a
directory with no row, and a row with no directory. It also recomputes each
heading's counts from the plans' checkboxes, so a set whose work has landed
cannot keep reading as open — "7 open of 8" was arithmetically true on
2026-11-05 while five of those seven carried only their manual checkpoint.
`open of N` therefore refuses a row that awaits a human; say
`5 awaiting manual verification` instead. Read the section you edited as well:
a registry read cannot tell a row filed under the wrong mode from a correct one,
and `open of N`'s total is the source audit's set size, which the guard only
range-checks.

---

## 9. A zero-result search is scoped to the search, not the tree

**Symptom (2026-10-22).** Asking for the `ponytail*` skills, both the content
search and the glob tool returned 0 matches. The two skills were present, one
directory away, under `.agents/skills/`.

**Root cause.** Both tools skip hidden files and dot-directories. `.agents/` is
hidden, so no pattern can match inside it from any depth — even a glob naming
the dot-path explicitly (`.agents/skills/ponytail*/SKILL.md`) returns nothing,
while the file exists.

**Correct approach.** Before concluding "absent", widen the probe: `ls -d`,
`find` or `git ls-files` in a terminal, which see dotfiles. Report an empty
result as "no match in the searched scope", never as "does not exist", and say
which scope was searched.

---

## Prevention checklist (run before issuing a tool call)

1. One command per need; write a script file once a command gets complicated.
2. Anchor all project operations to the workspace root.
3. On any tool error, change the approach — do not re-issue the identical call.
4. Environment-dependent tests SKIP, never assert live state.
5. Match errors by type or exact phrase.
6. Read the line, not just the check result.
7. Do not hand-edit generated files.
8. A zero-result search is a fact about its scope; widen it (hidden files, other
   roots) before concluding absence.

---

## Quick reference: which tool for which situation

| Situation | Correct tool |
|-----------|--------------|
| Explore repo layout | directory listing / glob, anchored to the workspace |
| Find files or symbols by pattern | content search with context lines |
| Read specific files | file reader, windowed with offset/limit for large files |
| Edit an existing file | string-replace edit (batch multiple replacements per call) |
| Create or overwrite a file | file writer |
| Run the suite / lint / cargo | terminal, with the venv interpreter and exit status preserved |
| Long build or service | background terminal; inspect logs and confirm it is still running |
| Ask a design question | ask the user, once, with concrete options |
