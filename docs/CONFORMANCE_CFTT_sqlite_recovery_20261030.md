# CFTT Federated Testing — SQLite data recovery — self-run report

**Tool under test:** KokertechDFS v1.4.0 (engine `dfs` v1.4.0), commit `40840e4`,
tag `v1.4.0`.
**Suite:** NIST CFTT Federated Testing, *Portable Web Server 2.0* (the "Lite"
package), SQLite data recovery module.
**Test cases:** `FedTest/HTDOCS/sqlite/SQLiteTestAssertions.pdf`, 6 pages, inside
`FedTest.zip`; recording columns from `TestingWorksheet.pdf` beside it.
**Run by:** own workstation, single run, 2026-10-30.
**Report kind:** Federated Testing self-run. NIST states the suites "allow any
lab, agency, individual or vendor to test their tools using the same test
methodology CFTT uses"; this is that, run by the tool's author. **It is not a
NIST-issued test report**, and CFTT has not reviewed it.

---

## 1. What was run, and what was substituted

NIST publishes the suite as `FedTest.zip` on the Federated Testing page
(<https://www.nist.gov/itl/csd/secure-systems-and-applications/computer-forensics-tool-testing-program-cftt/federated>),
with the archive's hash stated on the page. The copy used here was checked
against it before anything was run:

```text
SHA-256 (FedTest.zip, downloaded 2026-10-30)
7AE47FCE0972A06E2E2C6AAB80EA991B23459FA3B26FEFA53E5679FA17E4233D
SHA-256 stated by NIST on the Federated Testing page
7AE47FCE0972A06E2E2C6AAB80EA991B23459FA3B26FEFA53E5679FA17E4233D   (match)
```

The suite's own readme (`cftt-document-sqlite-recovery-read-me`) directs the
tester to three data sets hosted at `cfreds.nist.gov`:

1. SQLite Databases (Header and Table info)
2. SQLite Data Recovery (deleted and modified records)
3. SQLite Database containing BLOB data

**Those data sets were not downloaded.** Every fixture in this run is generated
by the test suite itself
(`tests/conformance/test_cftt_sqlite_recovery.py`) with the parameters each test
action names — journal mode, encoding, page size, table count, row count — and
with planted markers whose recovery can be counted by identity instead of
compared by eye. A pass here is a statement about the tool on generated
databases that match the actions; it is **not** a statement about NIST's data
sets, and a report that used them could differ.

The exception is the `cfreds` header/table-info set, whose purpose (page size,
journal version, page count, encoding) is read directly from the generated
files' 100-byte headers by the suite, so the expectation is computed from the
bytes rather than from the actions that produced them.

### Environment

| Field | Value |
|---|---|
| Tool | KokertechDFS v1.4.0 (engine `dfs` v1.4.0) |
| Supplier | open-source project (GPL-3.0), in-repo build |
| Testing OS | Windows 10 Pro 22H2, build 19045 (`Windows-10-10.0.19045-SP0`) |
| Python | 3.14.0 (project virtualenv) |
| SQLite (fixture writer) | 3.50.4 |
| Date of run | 2026-10-30 |
| Commands exercised | `dfs forensics sqlite --deep`, `dfs forensics recover` |
| Revision | verdicts updated 2026-10-30 when G-1 (`ef69502`) and G-2 (`31ce260`) closed |

---

## 2. Verdicts

CFTT's worksheet vocabulary is used unchanged: **As Expected**, **Not As
Expected**, **NA** ("the tool does not provide support"). One verdict is added
for cases that are met in part, because collapsing it into either of CFTT's two
words would misstate what the tool does.

| Case | Title | Verdict | Assertions |
|---|---|---|---|
| SFT-01 | SQLite header parsing | **as expected** | CA-03, CA-06, CA-07 met; CA-04, CA-05 met as far as a closed file can answer them (<a href="#g-1">G-1</a>, closed) |
| SFT-02 | SQLite schema reporting | **as expected** | CA-08, CA-09, CA-10 met with `--deep` (CA-10 is opt-in; see §3) |
| SFT-03 | SQLite recoverable rows | **as expected** | CA-11, CA-12 met at value level; 100/100 deleted and 100/100 modified in both actions, with the cap's effect reported (<a href="#g-2">G-2</a>, closed) |
| SFT-04 | SQLite data element metadata | **as expected** | CA-13 met: every fragment names the file it came from |
| SFT-05 | SQLite schema data reporting (optional) | **as expected** | AO-01, AO-02, AO-03 met |
| SFT-06 | Recovered row metadata (optional) | **NA** | AO-04, AO-05 not provided (<a href="#g-3">G-3</a>) |
| SFT-07 | SQLite recovered data information (optional) | **partially as expected** | AO-06 met; AO-07 not (<a href="#g-4">G-4</a>) |
| SFT-08 | Journal sequencing / WAL timelining (optional) | **partially as expected** | AO-08 partial: frame order reported, transactions not (<a href="#sft-08">§3</a>) |

Core assertions CA-01 (no hash change) and CA-02 (journal-mode file retained)
were checked on both the analysis and the recovery path and are met; they are
the two CFTT assertions a tool can fail catastrophically and silently, so the
evidence for them is in §3 as well.

---

## 3. Evidence, case by case

### SFT-01 — header parsing (CA-03 … CA-07)

Three actions, every attribute compared with the header bytes of the file that
was created (offsets 16–17 page size, 18–19 journal write/read version, 28–31
page count, 56–59 text encoding):

| Action | Created as | Reported page size | Reported pages | Header pages | Reported encoding | Header encoding |
|---|---|---|---|---|---|---|
| SFT-01-UTF8-WAL | WAL, UTF-8, 4096 | 4096 | 2 | 2 | UTF-8 | UTF-8 |
| SFT-01-UTF16BE-PERSIST | PERSIST, UTF-16be, 1024 | 1024 | 7 | 7 | UTF-16be | UTF-16be |
| SFT-01-UTF16LE-OFF | OFF, UTF-16le, 8192 | 8192 | 2 | 2 | UTF-16le | UTF-16le |

**As expected, since G-1 closed on 2026-10-30.** With the `-wal` still beside
the database the tool reports `wal`. Once the database is closed cleanly — the
state CFTT's action leaves after `.quit`, because SQLite checkpoints and removes
the `-wal` — the header still records WAL (bytes 18 and 19 both `2`), and the
payload now says both things and which is which: `journal_mode: "delete"` with
`journal_mode_source: "connection"` is the private copy the analysis opened,
while `header_journal_mode: "wal"`, `write_version: 2` and `read_version: 2` are
the file's own answer, read from the header instead of asked of a connection.
When the two disagree the command prints one line — `Journal mode: header says
wal (write 2, read 2); opened copy says delete` — so the copy's mode is never
left to stand for the file's. CA-04 and CA-05 are met as far as a closed file can
answer them.

The PERSIST and OFF actions are a different matter and are not a tool defect:
neither mode name is stored in the file (both leave header versions at `1`), so
no tool can read the word "PERSIST" or "OFF" back from a closed database. The
tool reports `header_journal_mode: "rollback"` for both, which is what the bytes
say, with `delete` as the connection's mode. CFTT's worksheet asks for the mode
that was set; that one field is unanswerable from the file and is recorded here
as an ambiguity in the case, not as a failure.

### SFT-02 — schema reporting (CA-08 … CA-10)

Three tables, five columns each, 100 rows each, analysed with `--deep`:

- table names: `contacts`, `messages`, `call_log` — all reported;
- columns: 5 per table, reported with name, declared type, NOT NULL, default,
  primary-key flag;
- row counts: 100 per table, `row_count_source: counted`.

Without `--deep` the same tables report `row_count: null` and
`row_count_source: not computed`. That is deliberate — an exact count is a full
table scan — and it is what keeps the case honest: a tool that printed `0` for a
table it did not scan would fail CA-10 while looking like it passed. CFTT's
"report the number of rows" is therefore met **when the flag is used**, and the
report says which flag produced the number.

### SFT-03 — recoverable rows (CA-11, CA-12)

Both actions were built as CFTT describes: 10,000 rows, 100 rows deleted, 100
rows modified, then a hard stop. The hard stop is reproduced by taking the
database and its journal-mode file off disk while the connection is still open —
committed work present, sidecar unmerged, an uncommitted transaction in flight.

Markers make recall countable: a deleted row's body is
`https://cftt.example/deleted/<id>` (ids 101–200) and a modified row's **old**
body is `https://cftt.example/updated/<id>` (ids 1–100).

| Action | Deleted ids recovered | Modified ids recovered | Sources the values came from |
|---|---|---|---|
| SFT-03-WAL | 100 of 100 | 100 of 100 | `wal-frame` only |
| SFT-03-PERSIST | 100 of 100 | 100 of 100 | `main-db`, `freelist-page`, `rollback-journal` |

That is the case's conformance indicator — "data reports deleted, and modified
row data as specified in each test action" — met in full for the 200 values the
action specifies. CA-12 is met in the strongest form available: the WAL action's
values came from the `-wal` frames and the PERSIST action's from the database,
its freelist pages **and** the `-journal`.

The run that produced this table set `--max-fragments 200000`, so the cap never
bound and the counts are a census of what the scans found. Since 2026-10-30 that
is checkable rather than assumed: `summary.max_fragments` names the cap in force
and `summary.fragment_cap_reached` says whether the scan stopped there, so a
reader can tell a sample from a census without knowing the command line that was
used. See <a href="#g-2">G-2</a>.

Two limits belong in the same paragraph as the pass, because a reader will
otherwise over-read it:

- The uncommitted transaction's value (`.../uncommitted/1`) was **not**
  recovered in either action. Its page had not reached the database, and CFTT's
  action does not require it; it is recorded here so "hard stop" is not read as
  "everything in memory was recovered".
- A fragment is a byte run, not a parsed cell. Recall is exact, but a URL cut by
  a cell boundary can be adjoined by neighbouring bytes, so the assertion is
  containment rather than equality: a page boundary may in principle invent an
  identity that was never planted. This run found none — every identity in the
  payload was one the actions planted — but the check is stated as containment
  because the tool recovers content, not cells. That is also why
  <a href="#g-3">G-3</a> exists.

### SFT-04 — data element metadata (CA-13)

Every recovered element carries `origin`, naming the file the bytes were read
from. In both actions the set of origins is exactly the files that were read —
the database and its journal-mode file — and the `-wal`/`-journal` is attributed
in both. No fragment names a file that was not opened.

### SFT-05 — schema data reporting (AO-01 … AO-03)

`CREATE TABLE` text, declared column types (`INTEGER`, `TEXT`, `REAL`, `BLOB`)
and the primary-key flag are all reported, with exactly one primary key on the
fixture. Met.

### SFT-06 — recovered row metadata (AO-04, AO-05)

**NA.** No fragment says whether the row it came from was deleted or updated,
and none carries a row identity (primary key or rowid). The engine's recovery is
a content scan, not a page/cell parser, so the distinction CFTT asks for is not
available from its output. Recorded as <a href="#g-3">G-3</a>; the optional
vocabulary is the reason this does not downgrade SFT-03.

### SFT-07 — recovered data information (AO-06, AO-07)

**AO-06 met.** Every fragment carries an `offset`, and a sample of 50 offsets per
action was checked back against the file: each offset is inside the file the
fragment names, and the reported text is present in that file's bytes at that
offset.

**AO-07 not met.** No fragment names the table it came from. See
<a href="#g-4">G-4</a>.

### SFT-08 — journal sequencing / WAL timelining (AO-08)

Partial. The payload lists every `-wal` frame with `frame_index`, page number and
data offset, in file order and with contiguous indexes, which is the sequence a
transaction timeline would be built from. What CFTT asks for is the sequence of
*transactions*; commit boundaries and WAL salts are not reported, and frames are
read without filtering on commit order. The case is therefore recorded as
partially met and is not claimed as timelining.

### CA-01 and CA-02 — the evidence was not changed

Both commands were run against each fixture with the database and its sidecar
hashed before and after:

| Command | Fixture | DB SHA-256 unchanged | Sidecar SHA-256 unchanged | Sidecar still present |
|---|---|---|---|---|
| `forensics sqlite --deep` | SFT-03-WAL | yes | yes | yes |
| `forensics sqlite --deep` | SFT-03-PERSIST | yes | yes | yes |
| `forensics recover` | SFT-03-WAL | yes | yes | yes |
| `forensics recover` | SFT-03-PERSIST | yes | yes | yes |

This is the same property the repository states as a rule — evidence databases
are opened read-only, through a private copy when a log has to be consulted — and
it is the assertion CFTT's CA-01/CA-02 exist to catch.

---

## 4. Gaps this run found

G-3 and G-4 are engine-level: the tool recovers content, and CFTT's optional
cases ask for structure. G-1 and G-2 were report-level — the tool did the work
and the payload did not say so — and both were closed on 2026-10-30, in
`ef69502` and `31ce260`, with the verdicts above updated as they landed. Each
entry keeps what the run saw and records what changed.

<a id="g-1"></a>
**G-1 — journal mode is the connection's, not the file's (SFT-01, CA-04/CA-05).**
*Closed 2026-10-30.* The payload's `pragma.journal_mode` came from
`PRAGMA journal_mode` on the opened copy, so a WAL database whose `-wal` was
absent — the normal state after a clean close — reported `delete` while the
header said WAL, and neither header byte was reported at all. `pragma` now
carries `header_journal_mode` with `write_version`/`read_version` from header
bytes 18 and 19, plus `journal_mode_source: "connection"` on the unchanged key,
and the command prints the disagreement in one sentence. SFT-01 moved from
partially to as expected. `dfs/modules/forensics/sqlite_analyzer.py` and
`dfs_headless_cli/forensics.py`; pinned by
`tests/unit/test_forensics_sqlite_analyzer.py::test_the_header_journal_version_is_reported_beside_the_connections`.

<a id="g-2"></a>
**G-2 — the fragment cap is invisible (SFT-03, CA-11).**
*Closed 2026-10-30.* `--max-fragments` stopped the scan at N, and
`summary.truncated` described only the byte budget: a capped run reported
`truncated: false` and a `fragment_count` equal to the cap, so nothing
distinguished a sample from a census — and CFTT's CA-11 asks for *all*
recoverable rows. `summary` now carries `max_fragments` and
`fragment_cap_reached`; each source is asked for one fragment past the cap so a
scan that ends exactly at the cap is not called capped; and the command, its case
metadata, the TUI callback and the TUI result context all repeat the cap.
Pinned by
`tests/unit/test_forensics_recovery.py::test_a_fragment_cap_says_it_was_reached`.

<a id="g-3"></a>
**G-3 — recovered data is content, not rows (SFT-06, AO-04/AO-05).**
Fragments carry text, offset, source kind and origin — no rowid, no table, no
delete-versus-update reason, and no page/cell structure. Obtaining those means
parsing b-tree pages and WAL frames rather than scanning printable runs, which is
a different engine, not a flag.

<a id="g-4"></a>
**G-4 — no table name per recovered element (SFT-07, AO-07).**
Same root cause as G-3: the table a cell belongs to is only knowable from the
b-tree structure that a content scan does not walk.

A fifth observation, not a verdict: the recovery summary's `size_bytes` and
`scanned_bytes` describe the **main database file only**. In the WAL action they
read 4,096 bytes while 498,552 bytes of `-wal` were read and produced every
recovered value; `source_counts` shows the frames, but the size fields do not
include them. A reader taking `scanned_bytes` for "how much evidence was read"
would be wrong by two orders of magnitude.

---

## 5. What this report is worth, and what it is not

- It is one **self-run** pass of CFTT's SQLite methodology, on generated fixtures,
  at one version, on one platform. It has not been submitted to `cftt@nist.gov`
  and has not been reviewed by NIST. NIST's own statement is that sharing is
  optional; the value of an unshared report is that the method and the failure
  list are on the record.
- It says nothing about NIST's `cfreds` data sets, which were not used. A run
  against them is the next step, and the suite is written so that swapping the
  fixtures is the only change required.
- It says nothing about iOS, Android images, or the rest of the tool. The
  commands exercised are `dfs forensics sqlite` and `dfs forensics recover`.
- Two gaps remain above, both engine-level: recovered data is content, not rows,
  and no fragment names its table. The two report-level gaps were closed the same
  day this report was written, and the verdicts already reflect that — which is
  the argument for re-running the suite every release, since a closed gap is only
  closed for as long as a test says so.

## 6. Reproducing this run

```bash
# 1. The suite (deterministic, no device, no network)
./.venv/Scripts/python.exe -m pytest tests/conformance -q

# 2. The NIST material these cases transcribe
#    FedTest.zip, hash 7AE47FCE0972A06E2E2C6AAB80EA991B23459FA3B26FEFA53E5679FA17E4233D
#    https://www.nist.gov/itl/csd/secure-systems-and-applications/
#        computer-forensics-tool-testing-program-cftt/federated
#    -> FedTest/HTDOCS/sqlite/SQLiteTestAssertions.pdf
#    -> FedTest/HTDOCS/sqlite/TestingWorksheet.pdf

# 3. One case by hand, against any database
./.venv/Scripts/dfs.exe --cli forensics sqlite /path/to/evidence.db --deep --output analysis.json
./.venv/Scripts/dfs.exe --cli forensics recover /path/to/evidence.db --max-fragments 200000 --output recovery.json
```

The suite is `tests/conformance/test_cftt_sqlite_recovery.py`. It records the
case-to-verdict table in `CFTT_CASES`, and one of its tests reads this document
and fails if a case id or a gap id here is missing — so the table above and the
tests cannot drift apart silently.
