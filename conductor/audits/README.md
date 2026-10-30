# Audit reports

Point-in-time records from the `universal-audit-review` skill, tracked so a
later run can tell which pass is current instead of finding a pile of untracked
files in the repository root. They are history, not living documentation: each
file describes the tree as it stood when it ran, and every "worktree" note in a
report is as-of that moment, not now. A moved line number or a fixed finding is
expected, and the citation guard does not check this directory for the same
reason `conductor/archive/` is exempt.

One report here is not a tree pass: `AUDIT_SKILL_project-xray_20261030.md` audits
`project-xray-deep-scan-triscale-audit` rather than `Dfs`, and is named
`AUDIT_SKILL_<skill>_<date>.md` to keep it out of the `AUDIT_Dfs_<MODE>` series.
`ADVISORY_Dfs_<date>.md` is the same idea for a different skill: an
`improvement-advisor` run, which ranks recommendations rather than gating a
release, so it carries no severity gate and scaffolds no tracks.

A "review everything" pass writes three files: one for the modes whose artifact
is normally inline (`diff`, `spec`, `perf`, `ui`, `release`, in the `ALLMODES`
file), one for `repo` and one for `security`.

| Report | Ran against | Outcome |
|---|---|---|
| `AUDIT_Dfs_REPO_20261023.md` · `AUDIT_Dfs_SECURITY_20261023.md` | `1245cfd` plus the in-flight "failure is not an empty result" worktree | 9 repo findings (4 medium, 5 low) and 3 security (2 medium, 1 low); superseded by the 2026-10-24 pass |
| `AUDIT_Dfs_REPO_20261024.md` · `AUDIT_Dfs_SECURITY_20261024.md` · `AUDIT_Dfs_ALLMODES_20261024.md` | the worktree implementing the 2026-10-23 pass (46 files, +1,326 / −328) | 12 repo findings (4 medium, 8 low), 4 security (3 medium, 1 low), one needs-validation; this is the spec commits `9c5fddc` and `3a7bad2` implemented |
| `AUDIT_Dfs_REPO_20261024-2.md` · `AUDIT_Dfs_SECURITY_20261024-2.md` · `AUDIT_Dfs_ALLMODES_20261024-2.md` | `3a7bad2` | 6 repo findings (3 medium, 3 low) and 2 security (1 medium, 1 low) — 4 distinct defects — release gate `BLOCK`; all six fixed, see below |
| `AUDIT_Dfs_REPO_20261024-3.md` · `AUDIT_Dfs_SECURITY_20261024-3.md` · `AUDIT_Dfs_ALLMODES_20261024-3.md` | `0d1e7d1` | 5 repo findings (1 high, 2 medium, 2 low) and 2 security, which are the same two root causes seen from the integrity and audit-trail sides — release gate `BLOCK`; superseded by the 2026-10-25 pass |
| `AUDIT_Dfs_ALLMODES_20261025.md` | `b63f255` | **current**: all seven modes in one file — 69 findings (5 high, 37 medium, 23 low, 2 info; 67 confirmed plus 2 needs-validation), release gate `ship with conditions`; every finding has a track under `conductor/tracks/*_20261025/` |
| `AUDIT_SKILL_project-xray_20261030.md` | `.agents/skills/project-xray-deep-scan-triscale-audit/` (local only) at `3b3d4eb` | **not a tree pass**: an audit of the x-ray skill itself — 15 findings on its scanner and report validator, 4 proven by running them (the prose/code split never fires, duplicate detection hashes a 2 MB prefix, the walk ignores `.gitignore`, the validator approves an empty report); repair plan in P0–P2; **P0 applied the same day** in the local skill (scanner 1.1.0, 8 tests) — F-4 and F-6–F-10 remain open |
| `ADVISORY_Dfs_20261031.md` | whole tree at `5b0b64d`, under a 100-finding cap the user set | **not an audit pass, and nothing was fixed**: 89 recommendations (80 Enhance, 7 Extend, 2 Rework) ranked by impact × confidence ÷ effort × risk, each with a verified `path:line`; one defect reproduced (a two-feed IOC sync records `database is locked` for the second feed); open tracks excluded by name |

## State of the 2026-10-25 pass (current)

This pass is a fresh read of `b63f255`, run over the whole tree in all seven
modes. It wrote **one** file rather than the three-file split described above:
`AUDIT_Dfs_ALLMODES_20261025.md` carries the `diff`, `repo`, `security`, `spec`,
`perf`, `ui` and `release` sections complete, because the user asked for every
mode in one pass and splitting it would have duplicated the shared header and
coverage ledger.

All 69 findings are **open**. Each has a scaffolded track whose plan still has
every checkbox unticked; nothing in this pass has been fixed. The five `high`
findings are `DIFF-1`/`REL-1` (the engine-only PyInstaller spec still omits the
lazy CLI groups), `REL-2` (CI neither builds nor starts a frozen bundle), `UI-1`
(the triage dialog reports success whatever the stages returned) and `PERF-1`
(the manifest viewer hashes all evidence on the GUI thread). `conductor/tracks.md`
lists the tracks by mode and names the three root causes that appear in two
modes each and must land as one change.

## State of the 2026-10-24 third pass (closed)

The third pass was a fresh read of `0d1e7d1`, written after the previous pass's
six fixes landed. It confirmed one defect that only half-landed and found four
new ones; all six are fixed, so none of this pass's findings is open:

| Fingerprint | Finding | Status |
|---|---|---|
| `e0fbe802` | `dfs forensics sqlite` opened its evidence database read-write, so SQLite checkpointed the WAL into the file and its hash changed | fixed in `ba20e17` and `a9c314f` — every reader in the evidence packages opens through `open_evidence_db`, which reads a private copy when the log has to be consulted, so neither the bytes nor the directory change; pinned by hash-and-listing tests and a source walk |
| `d6369bff` | `deauth_capture` still recorded the constant `"Target Network"`; the previous pass changed three of four sites | fixed in `f779e83` — the parameter is read, and a test asserts both the name and `None` |
| `a5b7a46d` | Every `dfs exploit` subcommand except `handshake-capture` ignored the case named at group level and wrote no record; the authorization trail is in-memory only | fixed in `f779e83` and `acb1889` — `ScopeCaseCommand` fills `case_dir` from the scope on all 30 commands (a test walks the tree for one added later), and scope and operation records now append to the case store's hash-chained event log |
| `1511e36f` | A rogue-AP SSID containing `/` or `:` crashed the record write after the AP was deployed | fixed in `f779e83` — `safe_record_name` reduces every interpolated value to one filename component |
| `f6b80839` | `deauth_capture` accepts `timeout_s` and never reads it | fixed in `c861ee9` — the deauthentication path checks every 5 s until the window closes and the CLI exposes `--timeout`; measured on a real clock, a 12 s window ran 12.0 s and made 3 checks |
| `7edbcc3c` | `HandshakeCheck.FOUND` is decided by the substring `"handshake"` in tshark's packet summary, which real tshark does not print | fixed in `2d8ec5b` — the check asks for `wlan_rsna_eapol.keydes.msgnr` and requires messages 2 and 3; a committed capture, the output real TShark 4.4.19 produces for it and a test that runs tshark when present pin the decision |

Both needs-validation items from this pass are settled. The tshark one is the
row above; the other — whether an interrupted `adb pull` leaves a parseable
partial file — was confirmed with a fake adb that writes half the payload and
exits 1, and fixed in `c3c04bd`: a pull transfers to a `.part` beside the destination
and is published only when adb reports success, and physical extraction counts a
partition by the pull's result rather than by a file existing at the path.

## State of the 2026-10-24 second pass (closed)

The second pass was a verification run over the two commits that implemented
the previous one. Its release gate blocked on four defects and it also reported
two lows; all six have since been fixed, and each one is recorded in
`CHANGELOG.md` under `[Unreleased]`:

| Fingerprint | Finding | Status |
|---|---|---|
| `4a17c0d9` | Footprint gate enumerated every build tree before filtering; its own test timed out | fixed in `7cd5c55` — the walk prunes before descending (54 s → 0.09 s) |
| `c4f0a7b2` | Handshake capture written to the system temp directory, outside the case | fixed in `7cd5c55` — `output_dir` is required and the command takes it from the case |
| `9d3be614` | Captured handshake recorded the constant `"Target Network"` as the ESSID | **partly** fixed in `c71eaf9` (three of four sites); the deauthentication path followed in `f779e83` |
| `0b5c7f31` | `.ab` payload copied without the extraction byte budget | fixed in `c71eaf9` — streamed through `copy_entry_bounded` |
| `e83a5b47` | A device with no Keystore 2.0 database is reported as a failed read | fixed in `2b0a16b` — absence is no longer recorded as a failure |
| `7c1de9a0` | `dfs --help` still imports every command group | fixed in `2b0a16b` — help renders from the registration table |

The pass's one needs-validation item — whether a file `airodump-ng` writes into
`/tmp` is world-readable — is no longer reachable: captures are written inside
the case, so the shared-directory exposure is gone. The `.cap` mode inside a
case directory is still unverified, but it is no longer a disclosure vector.

## Running a pass

The skill lives in `.agents/skills/universal-audit-review/`, which is local to a
machine and not tracked; a clean checkout has the reports but not the tool that
produced them. Each report's `Method` section names what ran, and the verification
script it names is `check_citations.py`, run as
`--report <file> --root .`. Name a new report
`AUDIT_Dfs_<MODE>_<YYYYMMDD>[-n].md` and add it to the table above, so the
newest pass stays findable.
